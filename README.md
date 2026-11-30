# [<img src="app/static/apple-touch-icon.png" width="32" height="32" alt=""> checkip.cloud](https://checkip.cloud)

checkip.cloud is a simple web interface and API implementation of for [`cloud_ip_checker.py`](https://github.com/mpawl/cloud-ip-checker). It is implemented in Docker. This is the system behind the publicly available service [checkip.cloud](https://checkip.cloud). This repository is associated with the following repository:
* [`cloud_ip_checker.py`](https://github.com/mpawl/cloud-ip-checker) is the logic behind this web implementation. 

## Data Sources

checkip.cloud queries against the following providers:

* Amazon Web Services (AWS)
* Google Services
* Google Cloud Platform (GCP)
* Microsoft Azure 
* Microsoft 365 (M365)
* Oracle Cloud Infrastructure (OCI)
* Digital Ocean
* Linode
* Cloudflare
* Fastly

See [`cloud_ip_checker.py`](https://github.com/mpawl/cloud-ip-checker) for more information on where this data comes from and how the data sources can be updated. 

The bundled provider data lives in [`cloud_ip_checker/cloud_ip_data/`](cloud_ip_checker/cloud_ip_data/). The web application passes that directory to `CloudIPChecker` explicitly, so Docker and local server runs do not depend on the process working directory. The bundled `cloud_ip_checker.py` remains byte-for-byte identical to its source repository.

## Web UI

The web UI is simple. It takes an IP as input and prints output in a simple HTML table. 

## Web lookups

Open `/ip/<ip>` to look up a single IPv4 or IPv6 address in the browser. For example,
`https://checkip.cloud/ip/104.16.0.1` shows the matches in the provider ranges the site tracks.
You can bookmark or share the URL. The results reflect the provider data available when you open it.
Lookup URLs can appear in browser history and web server access logs.

## API

The API endpoint is available at `/api/ip/<ip here>`. A `JSON` object is returned to the query. Errors are returned if the IP is not found or if the input is not an IP address. 

Below is an example of the `JSON` output of a query using `curl`. 

```
curl -s http://<host>/api/ip/2620:1ec:4::152 | jq
{
  "ip": "2620:1ec:4::152",
  "matches": [
    {
      "provider": "Azure",
      "cidr": "2620:1ec:4::/46",
      "service": "AzureFrontDoor.FirstParty",
      "changeNumber": 20,
      "region": "",
      "regionId": 0,
      "platform": "Azure",
      "systemService": "AzureFrontDoor",
      "networkFeatures": [
        "API",
        "NSG",
        "UDR",
        "FW"
      ]
    },
    {
      "provider": "M365",
      "cidr": "2620:1ec:4::152/128",
      "serviceArea": "Exchange",
      "serviceAreaDisplayName": "Exchange Online",
      "id": 1,
      "urls": [
        "outlook.cloud.microsoft",
        "outlook.office.com",
        "outlook.office365.com"
      ],
      "tcpPorts": "80,443",
      "udpPorts": "443",
      "expressRoute": true,
      "category": "Optimize"
    },
    {
      "provider": "M365",
      "cidr": "2620:1ec:4::152/128",
      "serviceArea": "Exchange",
      "serviceAreaDisplayName": "Exchange Online",
      "id": 2,
      "urls": [
        "outlook.office365.com",
        "smtp.office365.com"
      ],
      "tcpPorts": "143, 587, 993, 995",
      "expressRoute": true,
      "category": "Allow",
      "notes": "POP3, IMAP4, SMTP Client traffic"
    }
  ]
}
```

## Configuration

* `ENABLE_LOGGING` enables application logs at `INFO` level when set to `true`. The app defaults to `false` when the variable is unset. The included Docker Compose configuration sets it to `true`. Uvicorn access logs are controlled separately.
* `CHECKIP_HOST_BIND` sets the host address and port that Docker Compose uses to publish the container's port `8000`. It defaults to `127.0.0.1:8000`, the host's loopback address on port `8000`.

When application logging is enabled, the app logs a valid `DO-Connecting-IP` value when supplied. It falls back to `X-Forwarded-For` if every address in the chain is valid. The log entry identifies the header and records the client address reported by Uvicorn separately.

On DigitalOcean App Platform, set `ENABLE_LOGGING=true` in the web service's [runtime environment variables](https://docs.digitalocean.com/products/app-platform/how-to/use-environment-variables/).

## Development

Runtime and development dependencies are pinned in the generated requirements files. To install the test dependencies and run the regression suite:

```
python -m pip install --require-hashes -r requirements-dev.txt
python -m pytest
```

The pinned source inputs are `requirements.in` and `requirements-dev.in`. After changing them, install `pip-tools` and regenerate the lock files with `pip-compile --generate-hashes --output-file=requirements.txt requirements.in` and `pip-compile --generate-hashes --output-file=requirements-dev.txt requirements-dev.in`.

CI runs the regression suite on Python 3.13 and 3.15, then builds the production Docker image and checks its dependency compatibility and HTTP endpoints. To run the same smoke checks against a local server:

```
python tests/smoke_server.py http://127.0.0.1:8000
```

The smoke checks use the bundled provider data to verify IPv4 and IPv6 lookups, HTML forms (URL-encoded and multipart), invalid and missing IPs, and the OpenAPI schema.
