---
name: xxe-prevention
description: Audit code for XML External Entity (XXE) flaws under OWASP A02:2025 (CWE-611, CWE-776), including XInclude, external DTDs and entity expansion, then route XML parsing through one hardened factory. Use for XXE, XML parser security, DTDs, or untrusted XML, SVG, SOAP, SAML and Office files.
---

# XXE prevention (OWASP A02:2025)

Audit a codebase for XML parsers that fetch external resources or expand entities without limits, then fix them. The fixes add **one** hardened XML factory per codebase and move parsing onto it. They never scatter parser flags across handlers.

Read [references/parsers.md](references/parsers.md) before judging any parser. It holds the per-library defaults, what was observed when running them, and the settings to use. Defaults differ by version, and by which library is on the classpath, so do not judge from memory.

Sources this skill follows. Read them when a case is unclear; do not restate them in the code or the report:
- OWASP Top 10 A02:2025 Security Misconfiguration: https://top10.owasp.org/2025/A02_2025-Security_Misconfiguration/
- OWASP XXE Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html
- CWE-611 Improper Restriction of XML External Entity Reference: https://cwe.mitre.org/data/definitions/611.html. Related: CWE-776 (entity expansion), CWE-918 (SSRF).
- W3C XInclude: https://www.w3.org/TR/xinclude/
- XML Data Retrieval, Black Hat EU 2013 (blind and out-of-band XXE): https://media.blackhat.com/eu-13/briefings/Osipov/bh-eu-13-XML-data-osipov-slides.pdf

Scope: application code, its parser configuration and its XML dependencies. Egress filtering and file permissions are outside the code. Report them as recommendations, never pretend code fixed them.

## Rules

1. **Judge the parser that actually runs.** Resolve the library and its version from the lockfile, and for Java the whole classpath. A call that is safe on the JDK parser can be unsafe when Xerces is present.
2. **One factory.** Create (or extend, if one exists) a single module such as `safe_xml.py`, `SecureXml.java`, `SafeXml.cs`. Nothing else constructs an XML parser for untrusted input.
3. **Refuse DTDs, do not filter them.** If the format does not need a DOCTYPE, reject it. This closes external entities, external DTDs and entity expansion together. Only when a DTD is truly required, disable each external source separately.
4. **Fail closed.** If a security feature is unsupported, let the exception stop the parse. Never catch it, log it and carry on with an unprotected parser.
5. **Never sanitize XML with regex or string search.** Encodings such as UTF-16 and nested entities bypass it.
6. **Do not swap the XML library** unless the current one cannot be made safe. Configure it.

## Workflow

### 1. Map the XML surface (read only)

Find every place XML is parsed, including places that do not look like XML:

- Formats that contain XML: SVG, DOCX, XLSX, PPTX, ODT, EPUB, RSS, Atom, SOAP, SAML, WebDAV, XMP, GPX, KML, XLIFF, PDF with XFA forms.
- Endpoints that accept XML by content negotiation. A JSON endpoint may also parse `application/xml` if an XML converter is installed.
- Libraries that parse for you: document converters, image tools, SAML and SOAP stacks, report engines.

Useful searches (adapt to the language):

```bash
# Java, Kotlin, Scala
grep -rnE "DocumentBuilderFactory|SAXParserFactory|XMLReaderFactory|XMLInputFactory|TransformerFactory|SchemaFactory|SAXReader|SAXBuilder|createUnmarshaller|XPathExpression|XMLDecoder|XmlMapper|setXIncludeAware" .
# Python
grep -rnE "lxml|xml\.(etree|dom|sax)|xmlrpc|defusedxml|resolve_entities|load_dtd|feature_external_ges|\.xinclude\(|ElementInclude|xmltodict" .
# PHP
grep -rnE "DOMDocument|simplexml_load|SimpleXMLElement|XMLReader|xml_parser_create|LIBXML_|SUBST_ENTITIES|libxml_(set_external_entity_loader|disable_entity_loader)|->xinclude\(" .
# .NET
grep -rnE "XmlDocument|XmlTextReader|XmlReader|XDocument|XPathDocument|XslCompiledTransform|XmlResolver|XmlUrlResolver|DtdProcessing|ProhibitDtd" .
# Node.js
grep -rnE "libxmljs|parseXml|noent|replaceEntities|fast-xml-parser|xml2js|xmldom" --include=*.js --include=*.ts --include=package.json --exclude-dir=node_modules .
# Ruby, Go, C, C++
grep -rnE "Nokogiri|REXML|\.noent|NOENT|\.dtdload|do_xinclude" --include=*.rb --include=Gemfile.lock .
grep -rnE "encoding/xml|libxml2|etree\"" --include=*.go --include=go.mod .
grep -rnE "xmlRead|xmlCtxt|XML_PARSE_|xmlXInclude|XercesDOMParser|SAX2XMLReader" --include=*.c --include=*.cc --include=*.cpp --include=*.h .
```

### 2. Inventory every parser

One row per construction site, not per file:

`file:line | library and version | input source | trusted? | DOCTYPE allowed? | external fetch possible? | XInclude? | limits`

Trace the input back. Uploads, request bodies, queue messages, third-party API responses and files written by users are untrusted. Mark the row **unknown** when the source cannot be proven; do not assume it is trusted.

### 3. Audit

Record findings as `ID | CWE | severity | file:line | what is wrong | fix`.

**X1 External general entities (CWE-611).** The parser resolves `<!ENTITY x SYSTEM "...">`. The result is local file disclosure or SSRF.

**X2 External DTD and parameter entities (CWE-611).** The parser fetches `<!DOCTYPE r SYSTEM "http://...">` or `%p;`, even when general entities are off. This is the usual half-fix: nothing is reflected in the response, but the request still leaves the server and data can be exfiltrated blind.

**X3 XInclude (CWE-611).** `xi:include` needs no DOCTYPE, so refusing DTDs does not stop it. Look for XInclude awareness or explicit `xinclude` calls on untrusted documents.

**X4 Secondary fetches (CWE-611, CWE-918).** XSD `schemaLocation`, `xs:import`, `xsl:import`, `document()` and custom resolvers. An untrusted stylesheet is code execution risk, not only XXE: never run one.

**X5 Entity expansion (CWE-776).** Billion laughs or quadratic blowup: limits absent, raised or disabled (`huge_tree`, `LIBXML_PARSEHUGE`, `XML_PARSE_HUGE`, a zero `entityExpansionLimit`), or an outdated parser.

**X6 Protection that does not protect.** Look specifically for:
- `setExpandEntityReferences(false)` used as the fix in Java;
- only `external-general-entities` disabled;
- `FEATURE_SECURE_PROCESSING` relied on with Xerces on the classpath;
- `LIBXML_NOENT` or `noent`, read as "no entities". It means the opposite: substitute them;
- `LIBXML_NONET` or `no_network` as the only control. Local files are still readable;
- a feature set after the parser was created, or on a different factory instance;
- a `catch` around `setFeature` that continues.

**X7 Vulnerable XML dependency.** A library that parses XML internally and is below its fixed version. The application code can be clean and still exposed. Check the lockfile against current advisories; parsers.md lists recent examples.

Severity guide: **High** for X1, X2, X3 or X4 reachable from untrusted input, also when nothing is reflected. **Medium** for X5, or for X1 to X4 where the input source is unknown. **Low** for a parser that is safe only through its version's default, with nothing explicit or tested to keep it that way. A parser that reads only files shipped with the application is not a finding; list it as such.

Do not report a parser as vulnerable because its name appears in a list. State which payload class gets through and why, and prove it with a test where the project can run.

### 4. Fix

Show the plan (factory location, call sites to move, formats that need a DTD) before editing more than a handful of files.

**Factory contract.** The module:
- takes bytes or a stream and returns the project's usual document type, so call sites change by one line;
- refuses DOCTYPE, keeps XInclude off, resolves nothing external;
- keeps the library's expansion and depth limits, and caps the input size before parsing;
- raises one error type that handlers map to a 400 response without echoing parser messages, because those can contain file paths or content;
- offers a separate, clearly named function if some format needs a DTD, for example `parse_with_local_dtd`, that maps known public ids to bundled files and refuses everything else.

Settings per library are in parsers.md. For X7, upgrade the dependency; check that the fixed module is the one resolved, not only the one declared.

**Tests.** Add tests that run each entry point against:
1. an external entity pointing to a **canary file** created by the test;
2. an external entity, an external DTD and a parameter entity pointing to a **listener on 127.0.0.1** started by the test;
3. an XInclude of the canary file;
4. a small nested-entity document;
5. a normal document of the real format, which must still parse.

Assert that the canary text is absent from the output **and** that the listener received zero requests. Checking only the output misses X2. Accept either a rejection or a harmless parse.

Include a control: show once that the same payload does reach the canary with an unsafe parser. Without it, a broken payload looks like a passing fix. Payloads are in parsers.md. Use only canary files and local listeners; never real system files, outside hosts or systems the user does not own.

**Prevent regressions.** If the project already runs a linter or SAST tool, turn on its XXE rules (Semgrep `java.lang.security.audit.xxe`, .NET CA3075 and CA3077), and ban direct parser construction outside the factory. Do not add a new tool without asking.

### 5. Report

Return:
1. A findings table (`ID | CWE | severity | file:line | issue | status: fixed / needs decision / out of scope`).
2. The parser inventory from step 2, before and after.
3. What changed: factory path, call sites moved, dependencies upgraded, tests added and their result.
4. Parsers that could not be verified, with the reason.
5. Recommendations outside the code, each one line: block outbound traffic from services that parse XML, run them with minimal file permissions, prefer JSON for new interfaces.

Do not claim the application is free of XXE. Say which parsers were checked, how, and which gaps remain.
