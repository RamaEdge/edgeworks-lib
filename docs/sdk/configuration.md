# Configuration

This guide covers all configuration options for the EdgeWorks Adapter SDK.

## Table of Contents

- [Default Configuration Values](#default-configuration-values)
- [Overriding Configuration](#overriding-configuration)
- [Using mTLS](#using-mtls)
- [ServiceAccount Token Authentication](#serviceaccount-token-authentication)
- [Reading Secrets from Kubernetes](#reading-secrets-from-kubernetes)

---

## Default Configuration Values

All configuration constants are defined in `edgeworks_sdk.config` and can be overridden when creating SDK instances.

### JournalClient Configuration

| Constant | Default | Description |
|----------|---------|-------------|
| `DEFAULT_MAX_RETRIES` | `2` | Maximum retry attempts for transient failures (3 total attempts) |
| `DEFAULT_MAX_BLOCK_TIME` | `300.0` | Maximum time (seconds) to block when backpressure is active |
| `DEFAULT_BLOCK_RETRY_INTERVAL` | `1.0` | Interval (seconds) between backpressure state checks |
| `BACKOFF_BASE` | `2` | Base for exponential backoff (results in 1s, 2s, 4s, 8s delays) |

### HTTPTransport Configuration

| Constant | Default | Description |
|----------|---------|-------------|
| `DEFAULT_TIMEOUT` | `30.0` | Overall request timeout (seconds) |
| `DEFAULT_CONNECT_TIMEOUT` | `10.0` | Connection establishment timeout (seconds) |
| `DEFAULT_READ_TIMEOUT` | `30.0` | Response read timeout (seconds) |
| `DEFAULT_WRITE_TIMEOUT` | `30.0` | Request write timeout (seconds) |
| `DEFAULT_POOL_TIMEOUT` | `5.0` | Connection pool acquisition timeout (seconds) |
| `DEFAULT_MAX_CONNECTIONS` | `100` | Maximum connections in pool |
| `DEFAULT_MAX_KEEPALIVE_CONNECTIONS` | `20` | Maximum keepalive connections |
| `DEFAULT_KEEPALIVE_EXPIRY` | `5.0` | Keepalive connection expiry (seconds) |

---

## Overriding Configuration

You can override any default value when creating SDK instances:

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport

# Override JournalClient defaults
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(
    transport=transport,
    max_retries=5,                    # Override DEFAULT_MAX_RETRIES
    max_block_time=600.0,             # Override DEFAULT_MAX_BLOCK_TIME (10 minutes)
    block_retry_interval=2.0,         # Override DEFAULT_BLOCK_RETRY_INTERVAL
)

# Override HTTPTransport defaults
transport = HTTPTransport(
    url="https://journal:8080",
    timeout=60.0,                     # Override DEFAULT_TIMEOUT
    connect_timeout=20.0,              # Override DEFAULT_CONNECT_TIMEOUT
    max_connections=200,               # Override DEFAULT_MAX_CONNECTIONS
    keepalive_expiry=10.0,            # Override DEFAULT_KEEPALIVE_EXPIRY
)
```

---

## Using mTLS

The SDK supports mTLS (mutual TLS) for secure communication with the Event Journal. mTLS is **optional by default** - you can enable it by providing certificate paths and setting `require_cert=True` if you want the SDK to refuse to start without valid certificates.

### Certificate Configuration

Certificates are typically mounted from Kubernetes secrets (managed by cert-manager).
The SDK loads certificates from file paths and validates them on initialization.

```python
from edgeworks_sdk.transports import HTTPTransport

# Production: Use cert_path and key_path from Kubernetes secrets
transport = HTTPTransport(
    url="https://journal:8080",
    cert_path="/etc/certs/tls.crt",  # From Kubernetes secret mount
    key_path="/etc/certs/tls.key",   # From Kubernetes secret mount
    verify="/path/to/ca.pem",         # CA certificate for server verification
    require_cert=True,                # Required in production
)
```

### Legacy API (Still Supported)

```python
# Legacy: Using cert tuple (still supported for backward compatibility)
transport = HTTPTransport(
    url="https://journal:8080",
    cert=("/path/to/cert.pem", "/path/to/key.pem"),  # Client certificate tuple
    verify="/path/to/ca.pem"                         # CA certificate
)
```

### Certificate Validation

The SDK validates certificates on initialization when provided:
- **Certificate files must exist** - raises `CertificateError` if files are missing
- **Certificate must be valid PEM format** - raises `CertificateError` if format is invalid
- **Key must be valid PEM format** - raises `CertificateError` if format is invalid
- **Certificate and key must match** - raises `CertificateError` if they're not a pair
- **SDK refuses to start** - if `require_cert=True` and certificates are invalid or missing

**Note:** The SDK validates certificate format and matching. Certificate chain validation
and expiration checks happen during the TLS handshake with the Event Journal server.

### Certificate Rotation

Certificate rotation is handled entirely by cert-manager and Kubernetes:
- cert-manager generates and rotates certificates automatically
- Kubernetes updates the mounted secret files when certificates are rotated
- The SDK uses certificates from the mounted file paths
- No additional rotation logic is needed in the SDK

### Certificate Requirements

By default, mTLS is optional (`require_cert=False`). You can use the SDK without certificates
for development or when mTLS is not required.

```python
# With mTLS (optional, but recommended for production)
transport = HTTPTransport(
    url="https://journal:8080",
    cert_path="/etc/certs/tls.crt",
    key_path="/etc/certs/tls.key",
    require_cert=True,  # SDK refuses to start without valid certificates
)

# Without mTLS (default, for development or when not required)
transport = HTTPTransport(
    url="https://journal:8080",
    # No certificates needed
)
```

**Note:** When `require_cert=True`, the SDK will refuse to start without valid certificates.
When `require_cert=False` (default), certificates are optional and the SDK will work without them.

---

## ServiceAccount Token Authentication

The SDK automatically supports Kubernetes ServiceAccount token authentication. When running in a Kubernetes environment, the SDK will automatically read the ServiceAccount token from the standard mount point (`/var/run/secrets/kubernetes.io/serviceaccount/token`) and include it as a Bearer token in the `Authorization` header for all HTTP requests.

**Automatic Behavior:**
- The SDK automatically reads the ServiceAccount token on first use
- The token is cached for the lifetime of the transport instance
- The token is included in all HTTP requests (`append()` and `get_backpressure_state()`)
- If the token is not available (e.g., running outside Kubernetes), the SDK continues to work without it

**No Configuration Required:**
```python
# ServiceAccount token is automatically used if available
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Token is automatically included in requests
result = client.append(event)
```

**Behavior:**
- If the token exists at the standard Kubernetes mount point, it is automatically loaded and used
- If the token does not exist (e.g., running outside Kubernetes), the SDK works without it
- Token reading errors are logged as warnings but do not prevent the SDK from functioning
- The token is cached after first read to avoid repeated file I/O

This enables seamless authentication in Kubernetes environments without requiring explicit configuration.

---

## Reading Secrets from Kubernetes

The SDK provides a simple helper for reading secrets from Kubernetes-mounted secret files. Secrets are typically mounted as files in the pod filesystem from Kubernetes Secret resources.

**Basic Usage:**

```python
from edgeworks_sdk.helpers.secrets import read_secret, read_secret_required

# Read an optional secret (returns None if not found)
api_key = read_secret("/etc/secrets/api-key")
if api_key:
    # Use the secret
    headers = {"Authorization": f"Bearer {api_key}"}

# Read a required secret (raises SecretError if not found)
required_token = read_secret_required("/etc/secrets/required-token")
headers = {"X-API-Token": required_token}
```

**Behavior:**
- Secrets are read from file paths where Kubernetes mounts Secret resources
- `read_secret()` returns `None` if the secret file does not exist (for optional secrets)
- `read_secret_required()` raises `SecretError` if the secret file does not exist (for required secrets)
- Whitespace is stripped by default (can be disabled with `strip=False`)
- Permission errors and invalid encoding raise `SecretError` to indicate configuration problems

**Example: Using Secrets for External System Authentication**

```python
from edgeworks_sdk import JournalClient
from edgeworks_sdk.transports import HTTPTransport
from edgeworks_sdk.helpers.secrets import read_secret_required

# Read credentials for external system
opcua_username = read_secret_required("/etc/secrets/opcua-username")
opcua_password = read_secret_required("/etc/secrets/opcua-password")

# Use credentials to connect to external system
# ... connect to OPC UA server using username/password ...

# Create SDK client
transport = HTTPTransport(url="https://journal:8080")
client = JournalClient(transport=transport)

# Append events
result = client.append(event)
```

**Kubernetes Secret Mounting:**

Secrets are typically mounted in the pod via volume mounts:

```yaml
apiVersion: v1
kind: Pod
spec:
  containers:
  - name: adapter
    volumeMounts:
    - name: secrets
      mountPath: /etc/secrets
      readOnly: true
  volumes:
  - name: secrets
    secret:
      secretName: adapter-secrets
```

This mounts the `adapter-secrets` Secret as files in `/etc/secrets/`, where each key in the Secret becomes a file.

**Alternative: Environment Variables**

While file-based secrets are recommended for production (better security, supports rotation), you can also use environment variables if preferred:

```python
import os

# Option 1: File-based (recommended for sensitive secrets)
api_key = read_secret("/etc/secrets/api-key")

# Option 2: Environment variable (simpler, but less secure)
api_key = os.getenv("API_KEY")
```

**Error Handling:**

```python
from edgeworks_sdk.helpers.secrets import SecretError, read_secret_required

try:
    api_key = read_secret_required("/etc/secrets/api-key")
except SecretError as e:
    # Handle configuration error
    logger.error(f"Failed to read required secret: {e}")
    raise
```

---

## Related Documentation

- [Quick Start Guide](./usage.md#quick-start) - Get started with the SDK
- [Appending Events](./appending-events.md) - How to append events to the Journal
- [Error Handling](./appending-events.md#error-handling) - Understanding SDK errors
