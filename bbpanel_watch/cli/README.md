# watch_cli documentation

Watch Tower CLI is a tool to fetch data from database inside command-line interface.

Watch Tower CLI has four subcommands:
1. [subdomain](#subdomain)
2. [live](#live)
3. [http](#http)
4. [program](#program)

## subdomain

```
usage: cli.py subdomain [-h] [-dt DETAIL] [-pn PROGRAM] [-d DOMAIN] [-pv PROVIDER] [-f] [-c] [-j]

options:
  -h, --help            show this help message and exit
  -dt DETAIL, --detail DETAIL
                        Returns details of passed asset. (incompatible with other options)
  -pn PROGRAM, --program PROGRAM
                        Returns all assets for passed program.
  -d DOMAIN, --domain DOMAIN
                        Returns all assets for passed domain.
  -pv PROVIDER, --provider PROVIDER
                        Returns all assets found by passed provider.
  -f, --fresh           Returns only fresh assets.
  -c, --count           Returns count of assets.
  -j, --json            Returns json lines output if provided.

```
### Example Usage:

- Fetch details of `sub1.example.com` subdomain:
    ```sh
        watch_cli subdomain --detail sub1.example.com
    ```
- Fetch all subdomains of `example` program:
    ```sh
        watch_cli subdomain --program example
    ```
- Fetch all subdomains of `example.com` domain
    ```sh
        watch_cli subdomain --domain example.com
    ```
- Fetch number of subdomains for domain `example.com`
    ```sh
        watch_cli subdomain -c -d example.com
    ```
- Fetch fresh assets that are added in the last 24 hours for `example.com` in json lines format.
    ```sh
        watch_cli subdomain -d example.com -j -f
    ```

## live

```
usage: cli.py live [-h] [-dt DETAIL] [-pn PROGRAM] [-d DOMAIN] [-pv PROVIDER] [-f] [-c] [-j] [-tg TAG]

options:
  -h, --help            show this help message and exit
  -dt DETAIL, --detail DETAIL
                        Returns details of passed asset. (incompatible with other options)
  -pn PROGRAM, --program PROGRAM
                        Returns all assets for passed program.
  -d DOMAIN, --domain DOMAIN
                        Returns all assets for passed domain.
  -pv PROVIDER, --provider PROVIDER
                        Returns all assets found by passed provider.
  -f, --fresh           Returns only fresh assets.
  -c, --count           Returns count of assets.
  -j, --json            Returns json lines output if provided.
  -tg TAG, --tag TAG    Returns live subdomains with passed ip tag [public, private, cdn]
```
## Example Usage:

- Fetch details of `resolved.sub1.example.com` subdomain:
    ```sh
        watch_cli live --detail resolved.sub1.example.com
    ```
- Fetch resolved subdomains of `example` program:
    ```sh
        watch_cli live --program example
    ```
- Fetch resolved subdomains of `example.com` domain
    ```sh
        watch_cli live --domain example.com
    ```
- Fetch number of resolved subdomains for domain `example.com`
    ```sh
        watch_cli live -c -d example.com
    ```
- Fetch fresh assets that are resolved in the last 24 hours for `example.com` in json lines format.
    ```sh
        watch_cli live -d example.com -j -f
    ```
- Fetch assets with public ip.
    ```sh
        watch_cli live --tag public
    ```

## http

```
usage: cli.py http [-h] [-dt DETAIL] [-pn PROGRAM] [-d DOMAIN] [-pv PROVIDER] [-f] [-c] [-j] [-td TECH] [-tl TITLE] [-sc STATUS_CODE] [-lt] [-fu]

options:
  -h, --help            show this help message and exit
  -dt DETAIL, --detail DETAIL
                        Returns details of passed asset. (incompatible with other options)
  -pn PROGRAM, --program PROGRAM
                        Returns all assets for passed program.
  -d DOMAIN, --domain DOMAIN
                        Returns all assets for passed domain.
  -pv PROVIDER, --provider PROVIDER
                        Returns all assets found by passed provider.
  -f, --fresh           Returns only fresh assets.
  -c, --count           Returns count of assets.
  -j, --json            Returns json lines output if provided.
  -td TECH, --tech TECH
                        Returns all assets with passed technology.
  -tl TITLE, --title TITLE
                        Returns all assets with passed title.
  -sc STATUS_CODE, --status-code STATUS_CODE
                        Returns all assets with passed status code.
  -lt, --latest         Returns assets added in the last 12 hours.
  -fu, --fetch-urls     Returns urls of assets.
```

### Example Usage
- Fetch details of `resolved.sub1.example.com` http service:
    ```sh
        watch_cli http --detail resolved.sub1.example.com
    ```
- Fetch http services of `example` program:
    ```sh
        watch_cli http --program example
    ```
- Fetch http services of `example.com` domain
    ```sh
        watch_cli http --domain example.com
    ```
- Fetch number of http services for domain `example.com`
    ```sh
        watch_cli http -c -d example.com
    ```
- Fetch fresh http services that are added in the last 24 hours for `example.com` in json lines format.
    ```sh
        watch_cli http -d example.com -j -f
    ```
- Fetch assets with title `example title` and status code of `200`.
    ```sh
        watch_cli http -sc 200 --title "example title"
    ```
- Fetch urls of http services that are added in th last 12 hours for domain `example.com`.
    ```sh
        watch_cli http --fetch-urls --latest --domain example.com
    ```

## program

```
usage: cli.py program [-h] [-d DOMAIN | -dp DELETE_PROGRAM]

options:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        Returns details of passed domain's program.
  -dp DELETE_PROGRAM, --delete-program DELETE_PROGRAM
                        Deletes passed program.
```

### Example Usage:

- Fetch program associated with domain `example.com`
    ```sh
        watch_cli program -d example.com
    ```
- Delete program `example`
    ```sh
        watch_cli program -dp example
    ```