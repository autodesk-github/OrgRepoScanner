# GitHub Organization Repository Exporter

A standalone script that authenticates with a GitHub Personal Access Token (PAT) and exports organization repositories to a CSV file called `OrgRepoList.csv`.

## Features

- **PAT Authentication**: Uses GitHub Personal Access Token instead of GitHub App authentication
- **Enterprise-wide Scanning**: Automatically discovers and scans ALL organizations within a GitHub Enterprise instance
- **Single Organization Mode**: Can also process just a specific organization if desired
- **Comprehensive Repository Info**: Exports the same data structure as the existing `OrgRepoList` function:
  - Organization name
  - Repository name
  - Target name for migration (org_repo format)
  - Skip flag (for archived or LFS repos)
  - Archived status
  - Git LFS detection
  - Webhook detection
- **Multi-threaded Processing**: Uses ThreadPoolExecutor for efficient processing of large organizations
- **Progress Tracking**: Shows progress bar during repository processing per organization
- **Detailed Reporting**: Provides per-organization breakdowns and enterprise-wide summaries
- **GitHub Enterprise Support**: Works with both GitHub.com and GitHub Enterprise instances

## Prerequisites

- Python 3.6+
- Required packages: `PyGithub`, `tqdm`, `python-dotenv`
- GitHub Personal Access Token with appropriate scopes

## Installation

Install required packages:
```bash
pip install PyGithub tqdm python-dotenv
```

## Usage

### Environment Variables

Set your GitHub Personal Access Token in one of these environment variables:
- `GH_SOURCE_PAT` (preferred, matches existing scripts)
- `GH_PAT` (alternative)
- `GITHUB_PAT` (alternative)

Optional environment variables:
- `SOURCE_ORG_NAME`: Specific organization name to export (if not set, scans ALL organizations in the Enterprise)
- `OUTPUT_FILENAME`: Output CSV filename (default: "OrgRepoList.csv")
- `source_Git`: For GitHub Enterprise (default: "https://github.com")

### Command Line Usage

```bash
# Set your PAT token and organization (following existing script patterns)
export GH_SOURCE_PAT="your_pat_token_here"
export SOURCE_ORG_NAME="your-org-name"
export source_Git="https://your-github-enterprise.com"  # For GitHub Enterprise

# Run the script
python3 export_org_repos.py
```

### Interactive Usage

If environment variables are not set, the script will prompt you for:
1. GitHub Personal Access Token
2. Whether to scan all organizations or just a specific one
3. Organization name (if choosing specific organization mode)

### Enterprise vs Single Organization Mode

**Enterprise Mode** (default when `SOURCE_ORG_NAME` is not set):
- Discovers all organizations the PAT has access to
- Processes repositories from ALL organizations
- Provides comprehensive enterprise-wide reporting

**Single Organization Mode** (when `SOURCE_ORG_NAME` is set):
- Processes only the specified organization
- Faster for targeted migrations

### Example Output

The script creates a CSV file with the following structure:

| org   | name   | traget_name | skip  | archived | LFS   | Webhooks |
|-------|--------|-------------|-------|----------|-------|----------|
| myorg | repo1  | myorg_repo1 | False | False    | False | True     |
| myorg | repo2  | myorg_repo2 | True  | True     | False | False    |
| myorg | repo3  | myorg_repo3 | True  | False    | True  | False    |

## PAT Token Requirements

Your GitHub Personal Access Token needs the following scopes:
- `repo`: Full control of private repositories
- `read:org`: Read organization membership and teams

Generate a token at: https://github.com/settings/tokens

## Integration with Existing Scripts

This script generates the same CSV format as the existing `OrgRepoList` function in `CleanUp.py`, so the output can be used with:
- `ConvertForGEI`: Generate migration scripts
- Other existing migration tools in this repository

## Error Handling

The script includes comprehensive error handling for:
- Invalid or missing PAT tokens
- Organization access issues
- Network connectivity problems
- Repository processing errors

## GitHub Enterprise Support

For GitHub Enterprise instances, set the base URL (matches existing script pattern):
```bash
export source_Git="https://your-github-enterprise.com"
export GH_SOURCE_PAT="your_enterprise_pat_token"
export SOURCE_ORG_NAME="your-org-name"
python3 export_org_repos.py
```

## Performance

- Uses multi-threading for repository processing
- Progress bar shows real-time processing status
- Efficiently handles large organizations with hundreds of repositories
- LFS and webhook detection optimized for minimal API calls
