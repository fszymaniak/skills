# Framework behavior and handlers

**Observed** means the behavior was seen by raising an exception with a canary string and reading the response, in December 2026, on the version shown. **Documented** means it comes from the vendor's documentation and was not run. Other versions can differ: rerun the check instead of trusting the table.

## What the client gets by default

| Stack | Unhandled exception | Watch for | Basis |
|---|---|---|---|
| Express 5.3 | Full stack trace in HTML, **unless** `NODE_ENV=production` | Unset `NODE_ENV` means a leak, also for malformed JSON. `X-Powered-By` is sent in both modes | Observed |
| Fastify 5.12 | `500` with the exception **message**, in production too | Needs `setErrorHandler`. It does not cover 404 or bad URLs: also set `setNotFoundHandler` and `frameworkErrors` | Observed |
| Koa 3.3 | Generic text | `ctx.throw(4xx, msg)` sends the message, `ctx.throw(500, msg)` does not | Observed |
| NestJS 12.7 | Generic JSON | `HttpException(msg, 500)` sends the message | Observed |
| Apollo Server 6.0 | Exception message in every mode | Also `stacktrace`, unless `NODE_ENV` is `production` or `test`. `staging` leaks | Observed |
| Strawberry GraphQL 0.348 | Exception message in `errors` | Status is `200`, so status-based monitoring misses it | Observed |
| Next.js | Server Component errors: generic message and `digest` | Route Handlers and returned Server Action state contain whatever the code puts there | Documented |
| Flask 3.1 | Generic page | `flask --debug` or `app.run(debug=True)`: Werkzeug page with an interactive console, which can execute code | Observed |
| FastAPI 0.168 | Generic text | `HTTPException(detail=str(e))` is sent. The default 422 echoes `input`, passwords included. `FastAPI(debug=True)` sends the traceback **even with a handler for `Exception`** | Observed |
| Django 6.1 | Generic page | `DEBUG=True` shows the traceback and settings. Settings with names like `PASSWORD` are masked; a DSN named `MY_DSN` was shown in full | Observed |
| Django REST Framework 3.18 | Generic page | `Http404(msg)` and `PermissionDenied(msg)` send the message as `detail`, also with `DEBUG=False`. Plain Django views do not | Observed |
| Python gRPC 1.86 | Status `UNKNOWN` with `Exception calling application: <message>` | No setting involved. Needs a server interceptor or `context.abort` with fixed text | Observed |
| Spring Boot 4.0 | Generic JSON | Settings are `spring.web.error.include-*`. The old `server.error.include-*` names had no effect. Setting `spring.mvc.problemdetails.enabled` sends the `ResponseStatusException` reason and rejected parameter values as `detail` | Observed |
| Spring Boot 3.5 | Generic JSON | Settings are `server.error.include-*`. `include-stacktrace=on_param` lets any caller ask with `?trace=true` (seen on 4.0 with the new name) | Observed |
| ASP.NET Core | Developer exception page in `Development` when built with `WebApplication.CreateBuilder` | Needs `UseExceptionHandler`; a registered `IExceptionHandler` alone is never called. gRPC and SignalR hide messages unless `EnableDetailedErrors` is set | Documented |
| ASP.NET (.NET Framework) | Depends on `customErrors` | `mode="Off"` is a finding, `RemoteOnly` or `On` is not | Documented |
| Laravel 13 | `APP_DEBUG=false`: generic. `true`: trace, SQL with bound values, database path | A new project's `.env` has `APP_DEBUG=true`. `abort(500, msg)` sends the message to JSON clients even with debug off | Observed |
| PHP 8.3 | Without a `php.ini`, `display_errors` is on: message, path and trace, with status **200** | `php.ini-production` turns it off. Traces show call arguments unless `zend.exception_ignore_args` is on or the parameter is `#[\SensitiveParameter]` | Observed |
| Rails 8.1 | Generic, or the `public/500.html` file | `consider_all_requests_local = true` shows source and trace | Observed |
| Go net/http | Connection closed, no body | `http.Error(w, err.Error(), 500)` is the usual leak, and it is always application code | Observed (panic) |
| Gin 1.12 | `gin.Default()`: empty `500` | `gin.New()` has no recovery middleware | Observed (first part) |
| Echo 4.16 | Generic JSON | `e.Debug = true` adds the error text | Observed |

In front of the application (documented, check the installed version):

- **nginx**: `server_tokens off`. `error_page` handles nginx's own errors; `proxy_intercept_errors on` also replaces the application's error bodies, including useful 4xx ones, so limit it to 5xx codes.
- **Apache**: `ServerTokens Prod`, `ServerSignature Off`, `ErrorDocument`.
- **Tomcat**: `ErrorReportValve` with `showReport="false" showServerInfo="false"`. Tomcat rejects a malformed URL such as `/%zz` before Spring sees it (observed), so a Spring handler never covers that path.

## Test clients that hide the problem

| Client | Needed so the real response is tested |
|---|---|
| Starlette, FastAPI `TestClient` | `raise_server_exceptions=False` |
| Django `Client` | `raise_request_exception=False`, and `DEBUG=False` (the test runner's default) |
| Flask `test_client` | `PROPAGATE_EXCEPTIONS=False` when `TESTING` or `DEBUG` is on. The debugger page appears only on a real `flask --debug` server, not in the test client |
| Rails | `config.action_dispatch.show_exceptions = :all` and `consider_all_requests_local = false` |
| Express, Apollo | Run with `NODE_ENV=production`, and once with it unset |
| Spring `MockMvc` | Does not run the container's error dispatch. Use a real port (`RANDOM_PORT`) for these tests (documented) |

## Handlers

These were run against vulnerable sample apps, before and after. Adapt names and format to the project; do not paste them next to an existing handler.

### FastAPI

```python
import logging, uuid
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger("app.errors")

class PublicError(Exception):
    """The only exception whose text reaches the client. Never build it from another exception."""
    def __init__(self, status: int, code: str, title: str):
        super().__init__(title)
        self.status, self.code, self.title = status, code, title

TITLES = {400: "Bad request", 401: "Authentication required", 403: "Forbidden",
          404: "Not found", 405: "Method not allowed", 409: "Conflict", 413: "Request too large"}

def respond(exc, status, title, code="error", headers=None, **extra):
    error_id = uuid.uuid4().hex
    try:
        log.log(logging.ERROR if status >= 500 else logging.INFO,
                "error_id=%s status=%s", error_id, status, exc_info=exc)
    except Exception:
        pass
    return JSONResponse({"type": "about:blank", "title": title, "status": status, "code": code,
                         "error_id": error_id, **extra},
                        status, headers, media_type="application/problem+json")

def install(app: FastAPI) -> None:
    @app.exception_handler(PublicError)
    async def public(_: Request, e: PublicError):
        return respond(e, e.status, e.title, e.code)

    @app.exception_handler(HTTPException)          # drops `detail`: it is often built from str(e)
    async def http(_: Request, e: HTTPException):
        return respond(e, e.status_code, TITLES.get(e.status_code, "Request failed"), headers=e.headers)

    @app.exception_handler(RequestValidationError)  # drops `input` and `ctx`
    async def invalid(_: Request, e: RequestValidationError):
        fields = [{"field": ".".join(map(str, x["loc"])), "rule": x["type"]} for x in e.errors()]
        # exc=None: the exception text contains the submitted values
        return respond(None, 422, "Invalid input", "validation", errors=fields)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, e: Exception):
        return respond(e, 500, "Internal error")
```

Call `install()` on **every** mounted sub-app as well. A sub-app without it kept leaking in the test.

### Express

```javascript
const { randomUUID } = require('node:crypto');

class PublicError extends Error {            // the only error whose text reaches the client
  constructor(status, code, title) { super(title); Object.assign(this, { status, code, title }); }
}
const TITLES = { 400: 'Bad request', 401: 'Authentication required', 403: 'Forbidden', 404: 'Not found',
  405: 'Method not allowed', 409: 'Conflict', 413: 'Request too large', 415: 'Unsupported media type' };

function errorResponder(log) {
  return (err, req, res, next) => {          // four arguments, or Express does not treat it as an error handler
    const errorId = randomUUID();
    const s = err?.status ?? err?.statusCode;
    const status = Number.isInteger(s) && s >= 400 && s < 600 ? s : 500;
    try { log.error({ errorId, status, err }); } catch {}
    if (res.headersSent) return res.destroy(); // too late for a body; do not append error text to the stream
    const pub = err instanceof PublicError;
    res.status(status).type('application/problem+json').send(JSON.stringify({
      type: 'about:blank', status, error_id: errorId,
      title: pub ? err.title : TITLES[status] ?? (status < 500 ? 'Request failed' : 'Internal error'),
      code: pub ? err.code : 'error',
    }));
  };
}
module.exports = { PublicError, errorResponder };
// after every route and router:
//   app.use((req, res, next) => next(new PublicError(404, 'not_found', 'Not found')));
//   app.use(errorResponder(logger));
```

Express 5 forwards rejected promises to this handler. Express 4 does not: wrap async handlers, or the request hangs.

### Spring Boot

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.*;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@RestControllerAdvice
class ErrorResponder extends ResponseEntityExceptionHandler {
    private static final Logger log = LoggerFactory.getLogger(ErrorResponder.class);

    // Only with Spring Security: let its filter chain answer 401 or 403. Otherwise the catch-all makes them 500.
    @ExceptionHandler({AccessDeniedException.class, AuthenticationException.class})
    void security(RuntimeException e) {
        throw e;
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<Object> unexpected(Exception e, WebRequest request) {
        return handleExceptionInternal(e, null, new HttpHeaders(), HttpStatus.INTERNAL_SERVER_ERROR, request);
    }

    // Every built-in Spring MVC exception, and ResponseStatusException, ends here too.
    @Override
    protected ResponseEntity<Object> handleExceptionInternal(
            Exception e, Object body, HttpHeaders headers, HttpStatusCode status, WebRequest request) {
        String errorId = UUID.randomUUID().toString();
        MethodArgumentNotValidException invalid = e instanceof MethodArgumentNotValidException m ? m : null;
        if (invalid != null) log.info("error_id={} status={}", errorId, status.value());  // its text holds the values
        else if (status.is5xxServerError()) log.error("error_id={}", errorId, e);
        else log.info("error_id={} status={}", errorId, status.value(), e);
        HttpStatus known = HttpStatus.resolve(status.value());
        ProblemDetail problem = ProblemDetail.forStatus(status);   // no `detail`: it echoes input or the reason
        problem.setTitle(known != null ? known.getReasonPhrase() : "Request failed");
        problem.setType(URI.create("about:blank"));
        problem.setProperty("error_id", errorId);
        if (invalid != null) {                                    // field and rule only
            problem.setProperty("errors", invalid.getFieldErrors().stream()
                    .map(f -> Map.of("field", f.getField(), "rule", String.valueOf(f.getCode()))).toList());
        }
        return new ResponseEntity<>(problem, headers, status);
    }
}
```

Two traps, both seen in the test:
- With Spring Security, a catch-all `@ExceptionHandler(Exception.class)` turns a `@PreAuthorize` denial into a `500`. The first handler above restores the `403`. Remove it if the project has no Spring Security.
- The text of `MethodArgumentNotValidException` contains the rejected values. Logging the exception puts a mistyped password in the log. The same is true for Pydantic validation errors.

### GraphQL (Apollo Server)

```javascript
const SAFE = new Set(['GRAPHQL_PARSE_FAILED', 'GRAPHQL_VALIDATION_FAILED', 'BAD_USER_INPUT', 'BAD_REQUEST',
  'PERSISTED_QUERY_NOT_FOUND', 'OPERATION_RESOLUTION_FAILURE']);

const formatError = (formatted, error) => {
  const original = unwrapResolverError(error);              // from '@apollo/server/errors'
  const code = formatted.extensions?.code;
  if (SAFE.has(code) || (original instanceof GraphQLError && original.extensions?.public === true)) {
    return { message: formatted.message, locations: formatted.locations, path: formatted.path, extensions: { code } };
  }
  const errorId = randomUUID();
  logger.error({ errorId, err: original });
  return { message: 'Internal error', path: formatted.path, extensions: { code: 'INTERNAL_SERVER_ERROR', error_id: errorId } };
};
new ApolloServer({ typeDefs, resolvers, formatError, includeStacktraceInErrorResponses: false });
```

Application code must not throw errors with the codes in `SAFE` built from another exception's text. Validation errors also suggest field names ("Did you mean ..."), which reveals parts of the schema even with introspection off. Decide that together with introspection.
