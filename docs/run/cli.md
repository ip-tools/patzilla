(cli)=

# Command line

The `patzilla` command is a utility for patent data acquisition and processing.
It provides access to the same data source adapters used by the web
application.

## Configuration

You can invoke the command line interface without a configuration file by
providing credentials through environment variables.

### EPO OPS

```bash
export OPS_API_CONSUMER_KEY=your-consumer-key
export OPS_API_CONSUMER_SECRET=your-consumer-secret

patzilla ops usage
patzilla ops search "txt=(wind or solar) and energy"
```

### IFI CLAIMS Direct

```bash
export IFICLAIMS_API_URI=https://cdws21.ificlaims.com
export IFICLAIMS_API_USERNAME=acme
export IFICLAIMS_API_PASSWORD=secret

patzilla ificlaims search "text:(wind or solar) and energy"
```

### USPTO Open Data Portal

```bash
export USPTO_API_KEY=your-api-key

patzilla uspto search --limit 5 'inventorNameText:Smith'
patzilla uspto document 2021138233
```

For database-backed commands, provide the MongoDB connection using
`PATZILLA_DATABASE_URI`. The cache URI can be provided using
`PATZILLA_CACHE_URI`; otherwise the command line uses its local filesystem
cache.

## Advanced configuration

You can also use the command line interface with a PatZilla configuration
file:

```bash
export PATZILLA_CONFIG=/path/to/patzilla.ini
patzilla ops usage
patzilla ops search "txt=(wind or solar) and energy"
```

When `PATZILLA_CONFIG` is set, it takes precedence over environment variables
for the configured data sources. Unset it with `unset PATZILLA_CONFIG` to use
environment variables instead.

## Commands

Display the available commands and options:

```bash
patzilla --help
patzilla ops --help
patzilla ificlaims --help
patzilla uspto --help
```

### EPO OPS examples

```bash
# Inquire usage information for the last seven days.
patzilla ops usage

# Inquire usage information for a specific date range.
patzilla ops usage --date-start=2022-04-01 --date-end=2022-04-07

# Search EPO OPS published data and display XML or JSON.
patzilla ops search pn=EP666666 | xmllint --format -
patzilla ops search pn=EP666666 --json | jq

# Search EPO OPS title and abstract texts.
patzilla ops search "txt=(wind or solar) and energy"

# Inquire image information and acquire document images.
patzilla ops image-info --document EP0666666B1
patzilla ops image --document EP0666666B1 --page 1 > EP0666666B1-page1.pdf
```

### IFI CLAIMS examples

```bash
patzilla ificlaims search "text:(wind or solar) and energy"
```

### USPTO Open Data Portal examples

```bash
patzilla uspto search --limit 5 'inventorNameText:Smith'
patzilla uspto document 2021138233
```

See {ref}`connect` for credentials and settings for each data source.
