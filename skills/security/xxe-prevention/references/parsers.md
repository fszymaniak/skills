# XML parser defaults and hardened settings

"Observed" means the payloads at the end of this file were run against that version with a canary file and a local listener (December 2026). "Documented" means taken from vendor or OWASP documentation and not run. Defaults change, so for any other version check the changelog or run the payloads.

Columns: **Ent** = external general entity resolved, **DTD** = external DTD or parameter entity fetched.

## Java

External access is **on by default**. Observed on JDK 21; the JDK 26 security guide documents the same defaults.

| API, default settings | Ent | DTD | Status |
|---|---|---|---|
| `DocumentBuilderFactory`, `SAXParserFactory`, `XMLInputFactory`, `TransformerFactory`, `Validator` | yes | yes | observed, JDK 21 |
| Woodstox 7.1.0, JDOM2 2.0.6.1 `SAXBuilder` | yes | yes | observed |
| dom4j 2.1.4 `new SAXReader()` | yes | yes | observed |
| dom4j 2.1.4 `SAXReader.createDefault()`, `DocumentHelper.parseText` | no | no | observed |
| JAXB RI 4.0.5 `unmarshal(Reader)`, JDK parser | no | no | observed |
| The same JAXB call with Xerces 2.12.2 on the classpath | yes | yes | observed |

Partial fixes, observed on JDK 21:

| Setting alone | Ent | DTD |
|---|---|---|
| `setExpandEntityReferences(false)` | not in text | **still fetched** |
| `external-general-entities` = false | no | **still fetched** |
| StAX `isSupportingExternalEntities` = false | no | **external DTD still fetched** |
| `FEATURE_SECURE_PROCESSING` set explicitly, JDK parser | no | no |
| `FEATURE_SECURE_PROCESSING` set explicitly, Xerces 2.12.2 | **yes** | **yes** |
| `disallow-doctype-decl` = true, both parsers | no | no |
| `disallow-doctype-decl` = true plus `setXIncludeAware(true)` | no | no, but **XInclude reads files** |

`ACCESS_EXTERNAL_DTD` throws `IllegalArgumentException` on Xerces 2.12.2. That is the correct outcome: do not catch it.

Hardened settings:

```java
public final class SecureXml {
  private static final String NO_DOCTYPE = "http://apache.org/xml/features/disallow-doctype-decl";

  public static DocumentBuilderFactory dom() throws ParserConfigurationException {
    DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
    f.setFeature(NO_DOCTYPE, true);
    f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    f.setXIncludeAware(false);
    f.setNamespaceAware(true);
    return f;
  }

  public static XMLReader sax() throws ParserConfigurationException, SAXException {
    SAXParserFactory f = SAXParserFactory.newInstance();
    f.setFeature(NO_DOCTYPE, true);
    f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    f.setXIncludeAware(false);
    f.setNamespaceAware(true);
    return f.newSAXParser().getXMLReader();
  }

  public static XMLInputFactory stax() {
    XMLInputFactory f = XMLInputFactory.newFactory();
    f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
    return f;
  }

  /** Untrusted input for Transformer, Validator and JAXB: never pass them a raw StreamSource. */
  public static SAXSource source(InputSource in) throws ParserConfigurationException, SAXException {
    return new SAXSource(sax(), in);
  }
}
```

- `Transformer`, `Validator`, `Unmarshaller`: pass `SecureXml.source(...)`. Also set `ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_STYLESHEET` or `ACCESS_EXTERNAL_SCHEMA` to `""` on the factory where it is supported.
- dom4j: `new SAXReader(SecureXml.sax())`. JDOM2: `setFeature` with `disallow-doctype-decl` on the `SAXBuilder`.
- `XPath.evaluate(expr, InputSource)` parses internally: parse with `dom()` first and evaluate on the `Document`.
- If a DTD is required: set `external-general-entities`, `external-parameter-entities` and `load-external-dtd` to false, and install an `EntityResolver` that serves bundled files and throws for the rest. Returning `null` falls back to the default lookup.
- `java.beans.XMLDecoder` on untrusted input is a deserialization flaw. No parser setting fixes it.
- Expansion limits: JDK 24 lowered `entityExpansionLimit` from 64000 to 2500. A property set to 0 or less means no limit.

## Python

| API | Ent | DTD | Status |
|---|---|---|---|
| `xml.etree`, `minidom`, `xml.sax`, Python 3.13 with Expat 2.10.0 | no | no | observed |
| `xml.sax` with `feature_external_ges` = True | **yes** | **yes** | observed |
| lxml 6.1.3, default parser and `iterparse` | no | no | observed |
| lxml 6.1.3, `resolve_entities=True` | **yes, files** | blocked by `no_network` | observed |
| lxml 5.0 to 6.0.x, `iterparse()` and `ETCompatXMLParser()` | **yes** | | documented, CVE-2026-41066, fixed in 6.1.0 |
| lxml below 5.0, default parser | **yes** | | documented |

- The standard library has not resolved external general entities by default since Python 3.7.1. A plain `ElementTree` call on a current Python is therefore not X1. CVE-2013-1664 (expansion) and CVE-2013-1665 (external entities) concern Python 2.6 to 3.4.
- Expansion depends on Expat, which can come from the system: check `pyexpat.EXPAT_VERSION`. Expat 2.4.1 fixed billion laughs and quadratic blowup; 2.6.0 fixed quadratic runtime on large tokens.
- `xmlrpc` is open to decompression bombs: cap the size.

```python
# Standard library API: defusedxml. forbid_dtd is False by default.
from defusedxml.ElementTree import fromstring
root = fromstring(data, forbid_dtd=True)

# lxml: configure lxml itself. defusedxml.lxml is deprecated.
from lxml import etree

def parse_xml(data: bytes) -> etree._Element:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    root = etree.fromstring(data, parser)
    if root.getroottree().docinfo.internalDTD is not None:
        raise ValueError("DOCTYPE is not allowed")
    return root
```

Never call `.xinclude()` or `ElementInclude.include()` on untrusted trees.

## PHP

Observed on PHP 8.3 with libxml 2.9.14.

| Flags | Ent | DTD |
|---|---|---|
| none | no | no |
| `LIBXML_NOENT` | **yes** | parameter entities |
| `LIBXML_NOENT \| LIBXML_NONET` | **yes, files** | no |
| `LIBXML_DTDLOAD` or `LIBXML_DTDATTR` | no | **yes** |
| `LIBXML_DTDVALID` | **yes** | **yes** |
| `XMLReader::SUBST_ENTITIES` | **yes** | |
| `$doc->xinclude()` | reads files, no DOCTYPE needed | |

- Fix: remove those flags. Never pass `LIBXML_PARSEHUGE` for untrusted input.
- If substitution is required: `LIBXML_NO_XXE` (PHP 8.4 with libxml 2.13 or later), or `libxml_set_external_entity_loader(fn() => null)`, which blocked every case above. Passing `null` instead of a callback does not block anything. The callback is process-wide and also breaks `DOMDocument::load()`, `simplexml_load_file()` and `schemaValidate()` with a path (observed); read the file first and use `loadXML()` and `schemaValidateSource()`.
- `libxml_disable_entity_loader()` is deprecated since PHP 8.0. Its presence suggests code written for old libxml; check the flags next to it.

## .NET

| API | Ent | DTD | Status |
|---|---|---|---|
| `XmlReader.Create` defaults | refuses DOCTYPE | refuses DOCTYPE | observed, .NET 8 |
| `XmlDocument`, `XDocument`, `XmlTextReader` defaults | no | no | observed, .NET 8 |
| `XmlDocument` with `XmlResolver = new XmlUrlResolver()` | **yes** | **yes** | observed, .NET 8 |
| `XmlReader`, `DtdProcessing.Parse`, no resolver | no | no | observed, .NET 8 |
| `XmlReader`, `DtdProcessing.Parse` plus `XmlUrlResolver` | **yes** | **yes** | observed, .NET 8 |
| `XmlDocument`, `XmlTextReader` on .NET Framework below 4.5.2 | **yes** | **yes** | documented |

On ASP.NET the effective version is the lower of the installed one and `<httpRuntime targetFramework>` in Web.config. When that attribute is missing or below 4.5.2, treat the old defaults as active.

```csharp
var settings = new XmlReaderSettings { DtdProcessing = DtdProcessing.Prohibit, XmlResolver = null };
using var reader = XmlReader.Create(stream, settings);
var doc = new XmlDocument { XmlResolver = null };
doc.Load(reader);
```

## Node.js

| Library | Ent | DTD | Status |
|---|---|---|---|
| libxmljs2 0.37.0, libxmljs 1.0.11, defaults | no | no | observed |
| libxmljs2 `noent: true` | **yes, files** | no | observed |
| libxmljs `replaceEntities: true` or `noent: true` | **yes, files** | no | observed |
| fast-xml-parser 5.12.1, @xmldom/xmldom 0.9.12, xml2js 0.6.2 | no | no | observed |

- Fix for libxmljs and libxmljs2: remove `noent` and `replaceEntities`.
- fast-xml-parser: entity expansion CVE-2026-26278, fixed in 4.5.4 and 5.3.6. Set `processEntities: false` when entities are not needed.

## Ruby

| Library | Ent | DTD | Status |
|---|---|---|---|
| Nokogiri 1.19.7 defaults, CRuby | no | no | observed |
| `noent` | **yes, files** | no (NONET) | observed |
| `noent.nononet` | **yes** | parameter entities | observed |
| `dtdload.nononet` | no | **yes** | observed |
| `xinclude` option or `do_xinclude` | reads files, no DOCTYPE needed | | observed |
| REXML 3.3.9 | no | no | observed |

- Fix: remove `noent`, `dtdload`, `nononet`, `xinclude` and `huge` for untrusted input.
- JRuby below Nokogiri 1.19.4: `XML::Schema` ignores NONET (GHSA-8678-w3jw-xfc2). CRuby is not affected.

## Go, C, C++

- Go `encoding/xml` 1.27: no external fetch, unknown entities are an error (observed). Look for cgo bindings to libxml2 instead.
- libxml2 2.9 and later does not substitute entities by default (documented). Flag `XML_PARSE_NOENT`, `XML_PARSE_DTDLOAD`, `XML_PARSE_DTDATTR`, `XML_PARSE_DTDVALID`, `XML_PARSE_XINCLUDE`, `XML_PARSE_HUGE`. From 2.13, `XML_PARSE_NO_XXE` blocks external loading.
- Xerces-C++: `setDisableDefaultEntityResolution(true)`, or `XMLUni::fgXercesDisableDefaultEntityResolution` on `SAX2XMLReader` (documented).

## Vulnerable dependencies worth checking

Examples, not a complete list. Query an advisory database such as https://osv.dev for the versions in the lockfile.

- Apache Tika, CVE-2025-66516: XXE through an XFA form inside a PDF. Affects tika-core 1.13 to 3.2.1; fixed in tika-core 3.2.2. Upgrading only the PDF module is not enough.
- lxml, CVE-2026-41066: see Python above.
- fast-xml-parser, CVE-2026-26278: see Node.js above.

## Test payloads

Replace `CANARY` with the absolute path of a file created by the test, and `PORT` with the port of a listener the test starts.

```xml
<!DOCTYPE r [<!ENTITY x SYSTEM "file://CANARY">]><r>&x;</r>
```
```xml
<!DOCTYPE r [<!ENTITY x SYSTEM "http://127.0.0.1:PORT/entity">]><r>&x;</r>
```
```xml
<!DOCTYPE r SYSTEM "http://127.0.0.1:PORT/dtd"><r>ok</r>
```
```xml
<!DOCTYPE r [<!ENTITY % p SYSTEM "http://127.0.0.1:PORT/param"> %p;]><r>ok</r>
```
```xml
<r xmlns:xi="http://www.w3.org/2001/XInclude"><xi:include href="file://CANARY" parse="text"/></r>
```
```xml
<!DOCTYPE r [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;"><!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]><r>&c;</r>
```

The last one expands to only 1000 characters, so it is safe to run anywhere. It shows whether entities are expanded at all; use it to confirm that DOCTYPE is refused, not to measure limits.

SVG, DOCX and XLSX: put the same DOCTYPE or `xi:include` in the SVG, or in `word/document.xml` or `xl/workbook.xml` inside the archive.
