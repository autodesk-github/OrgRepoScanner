# GitHub Enterprise Repository Scanner

A high-performance Python script that scans GitHub Enterprise instances to discover and export repository information across all organizations. This tool helps with repository auditing, migration planning, and compliance reporting.

## 🚀 **Features**

- **Enterprise-wide Scanning**: Automatically discovers and scans ALL organizations within a GitHub Enterprise instance
- **PAT Authentication**: Uses GitHub Personal Access Token for secure authentication
- **Comprehensive Repository Analysis**: 
  - Git LFS detection via GraphQL for optimal performance
  - Webhook detection and reporting
  - Archived repository identification
  - Migration readiness assessment
- **High Performance**: Multi-threaded processing with GraphQL optimization
- **Detailed Reporting**: Generates CSV reports for further analysis
- **Progress Tracking**: Real-time progress bars during processing

## 📋 **Prerequisites**

- **Python 3.8+** installed on your system
- **Virtual Environment** (recommended - already included in this repo as `venv/`)
- **GitHub Personal Access Token** with appropriate permissions
- **Required Python packages** (already installed in the virtual environment):
  - `PyGithub`
  - `requests`
  - `python-dotenv`
  - `tqdm` (optional, has fallback)

## ⚙️ **Setup & Configuration**

### 1. Activate Virtual Environment

```bash
# Navigate to the project directory
cd /path/to/OrgRepoScanner

# Activate the virtual environment
source venv/bin/activate  # On macOS/Linux
# OR
venv\Scripts\activate     # On Windows
```

### 2. Set Environment Variables

The script requires a GitHub Personal Access Token. Set one of these environment variables:

```bash
# Primary option (recommended)
export GH_PAT="your_github_pat_token"

# Alternative options
export GH_SOURCE_PAT="your_github_pat_token"
export GITHUB_PAT="your_github_pat_token"
export GH_CLASSIC_PAT="your_github_pat_token"
```

### 3. Optional Configuration

```bash
# For GitHub Enterprise Server (default: https://github.com)
export source_Git="https://your-github-enterprise.com"
```

### 4. Create .env File (Optional)

Instead of exporting variables, create a `.env` file in the project root:

```env
# GitHub Personal Access Token
GH_PAT=your_github_pat_token

# GitHub Enterprise URL (optional)
source_Git=https://your-github-enterprise.com
```

## 🚀 **Running the Script**

With your virtual environment activated and environment variables set:

```bash
python export_org_repos.py
```

The script will:
1. **Authenticate** using your GitHub PAT
2. **Discover** all organizations you have access to
3. **Scan** repositories across all organizations in parallel
4. **Generate** detailed CSV reports

### Example Output

```
=== GitHub Enterprise Repository Scanner ===
Authenticated as: your-username
Discovering organizations in enterprise...
Found 3 organizations:
  - org1
  - org2  
  - org3

Scanning 3 organizations in parallel...
Scanning organizations: 100%|████████████| 3/3 [00:45<00:00, 15.2s/org]

=== Enterprise Scan Summary ===
Organizations scanned: 3 (up to 8 in parallel)
Total repositories: 1,247
Archived repositories: 89 (fast-tracked)
Active repositories: 1,158 (GraphQL optimized)
Repositories with LFS: 23 (GraphQL batch)
Repositories with webhooks: 156 (GraphQL batch)
Repositories to skip: 112

Output files:
  Organization summary: enterprise_orgs_summary.csv
  Detailed repository list: enterprise_repos_detailed.csv
```

## 📊 **Output Files**

The script generates two comprehensive CSV reports:

### 1. **enterprise_orgs_summary.csv**
Organization-level summary with scan results:

| org     | scan_success | repo_count | error_message |
|---------|-------------|------------|---------------|
| org1    | True        | 423        |               |
| org2    | True        | 567        |               |
| org3    | False       | 0          | Access denied |

### 2. **enterprise_repos_detailed.csv**
Detailed repository information for migration planning:

| org   | name   | target_name | skip  | archived | LFS   | Webhooks |
|-------|--------|-------------|-------|----------|-------|----------|
| org1  | repo1  | org1_repo1  | False | False    | False | True     |
| org1  | repo2  | org1_repo2  | True  | True     | False | False    |
| org1  | repo3  | org1_repo3  | True  | False    | True  | False    |

**Column Definitions:**
- `org`: Organization name
- `name`: Repository name  
- `target_name`: Suggested target name for migration (org_repo format)
- `skip`: `True` if repo should be skipped (archived or has LFS)
- `archived`: Repository archival status
- `LFS`: Git LFS usage detected
- `Webhooks`: Webhook configuration detected

## 🔧 **PAT Token Requirements**

Your GitHub Personal Access Token needs these scopes:

### **Classic Personal Access Token**
- `repo`: Full control of private repositories
- `read:org`: Read organization membership and teams
- `admin:org`: Read and write organization data (for webhooks)

### **Fine-grained Personal Access Token**
- **Repository permissions**: Contents (read), Metadata (read), Webhooks (read)
- **Organization permissions**: Members (read), Administration (read)

Generate a token at: https://github.com/settings/tokens

## 🎯 **Use Cases**

- **Migration Planning**: Identify repositories ready for migration vs. those needing manual intervention
- **Compliance Auditing**: Generate reports on LFS usage, webhooks, and repository status
- **Enterprise Visibility**: Get comprehensive view of all repositories across organizations
- **Resource Planning**: Understand repository distribution and complexity across your enterprise

---

# 🏗️ **Technical Documentation**

## **Architecture Overview**

The script uses a multi-layered approach for optimal performance:

1. **Authentication Layer**: PAT-based authentication with automatic GitHub Enterprise detection
2. **Discovery Layer**: Organization enumeration with parallel processing
3. **Data Collection Layer**: GraphQL-first approach with REST API fallback
4. **Processing Layer**: Multi-threaded repository analysis
5. **Output Layer**: Structured CSV generation with comprehensive reporting

## ⚡ **Performance Optimizations**

### **GraphQL Batch Operations**
- **LFS Detection**: Uses GraphQL to batch-fetch `.gitattributes` content across all repos
- **Webhook Detection**: Parallel GraphQL queries for webhook counts
- **Pagination Handling**: Efficient cursor-based pagination for large organizations

### **Multi-threading Architecture**
- **Organization Level**: Up to 8 organizations processed in parallel
- **Repository Level**: Configurable thread pool (default: `min(32, cpu_count + 4)`)
- **Smart Batching**: Archived repositories bypass expensive checks

### **API Optimization**
- **Selective Processing**: Archived repos skip LFS/webhook checks
- **Fallback Strategy**: GraphQL failures automatically fall back to REST API

## 🔧 **Core Functions**

### `get_repo_metadata_batch(org_name)`
- **Purpose**: GraphQL batch operation for LFS and webhook detection
- **Returns**: Dictionary mapping repo names to metadata
- **Optimization**: Single GraphQL query processes 100 repos per request

### `process_repo(repo, org_name, repo_metadata)`
- **Purpose**: Individual repository analysis with pre-fetched metadata
- **Smart Logic**: Skips expensive checks for archived repositories
- **Fallback**: Uses REST API if GraphQL data unavailable

### `scan_organization(client, org_name)`
- **Purpose**: Complete organization processing pipeline
- **Features**: Progress tracking, error handling, parallel repo processing
- **Returns**: Repository list, success status, counts, and error details

## 🚀 **Advanced Usage Patterns**

### **Large Enterprise Considerations**

The script is designed to handle large enterprises efficiently through its built-in optimizations. For very large scans, you can monitor progress in real-time:

```bash
# Monitor the log file while script is running
tail -f enterprise_scan.log
```

### **Selective Organization Scanning**

While the script automatically discovers all organizations, you can filter results:

```python
# Post-process CSV to filter specific organizations
import pandas as pd
df = pd.read_csv('enterprise_repos_detailed.csv')
filtered = df[df['org'].isin(['org1', 'org2'])]
filtered.to_csv('filtered_repos.csv', index=False)
```

### **Integration with Migration Tools**

```bash
# Generate migration-ready data
python export_org_repos.py

# Filter non-skipped repositories for migration
awk -F',' '$4=="False" {print}' enterprise_repos_detailed.csv > migration_ready.csv

# Generate organization-specific reports
awk -F',' 'NR==1 || $1=="target_org"' enterprise_repos_detailed.csv > target_org_repos.csv
```

## 🔍 **Monitoring & Observability**

### **Log Analysis**

The script provides comprehensive logging for monitoring large scans:

```bash
# Monitor authentication and discovery
grep "Successfully authenticated\|Found.*organizations" enterprise_scan.log

# Track organization processing
grep "Completed scan of" enterprise_scan.log

# Identify failed organizations
grep "Error in organization scan" enterprise_scan.log

# Monitor GraphQL vs REST API usage
grep "GraphQL\|REST API" enterprise_scan.log
```

### **Performance Metrics**

Key metrics tracked in logs:
- Organizations per minute processing rate
- Repositories per minute processing rate
- GraphQL success rate vs REST API fallback rate
- LFS detection accuracy
- Webhook detection coverage

## 🔧 **Customization & Extension**

### **Thread Pool Configuration**

The script uses configurable thread pools. Current settings in the code:

```python
# Repository-level threading (line 53)
max_workers = min(32, os.cpu_count() + 4)

# Organization-level threading (line 529) 
max_workers = min(len(org_names), 8)
```

You can modify these values in the script if needed for your environment.

### **Adding Custom Fields**

Extend the repository analysis by modifying the `process_repo` function:

```python
# Example: Add repository size and language detection
def process_repo(repo, org_name, repo_metadata=None):
    # ... existing code ...
    result = {
        # ... existing fields ...
        "size_kb": repo.size,
        "primary_language": repo.language or "Unknown",
        "last_updated": repo.updated_at.isoformat()
    }
```

## 📈 **Scalability Considerations**

- **Concurrent Organizations**: Limited to 8 parallel organizations (as coded in the script)
- **Repository Threading**: Up to 32 concurrent repository processing threads
- **GraphQL Batching**: Processes 100 repositories per GraphQL request
- **Memory Efficient**: Uses streaming processing rather than loading all data at once
- **Error Resilience**: Failed organizations or repositories don't stop the overall scan

---

## ❗ **Troubleshooting**

### **Authentication Issues**
- **No PAT token found**: Set one of the required environment variables (`GH_PAT`, `GH_SOURCE_PAT`, etc.)
- **Invalid PAT token**: Verify your token is valid and has the required scopes
- **403 Forbidden**: Check if your token needs SSO/SAML authorization for Enterprise organizations

### **Network & API Issues**
- **Timeout errors**: Network connectivity issues - retry the scan
- **GraphQL failures**: Script automatically falls back to REST API for individual operations

### **Organization Access Issues**
- **Organization not found**: Verify you have access to the organization
- **Empty results**: Check if your PAT has the correct organization permissions
- **Partial results**: Some organizations may require additional permissions

### **Common Solutions**
1. **Verify PAT scopes**: Ensure your token has `repo` and `read:org` permissions
2. **Check Enterprise SSO**: Authorize your PAT for SSO if using GitHub Enterprise with SAML
3. **Network connectivity**: Ensure you can reach your GitHub Enterprise instance
4. **Log files**: Check `enterprise_scan.log` for detailed error information

## 📝 **Logging**

The script creates detailed logs in `enterprise_scan.log` including:
- Authentication events
- Organization discovery
- Repository processing status
- Error details and stack traces
- Performance metrics

## 🔄 **Integration**

The generated CSV files are compatible with:
- GitHub Enterprise Importer (GEI) tools
- Custom migration scripts
- Data analysis tools (Excel, Python pandas, etc.)
- Repository management workflows

## 📞 **Support**

When reporting issues, please include:
- The complete error message
- Relevant log entries from `enterprise_scan.log`
- Your GitHub Enterprise version (if applicable)
- Environment details (Python version, OS)

**Note**: Always redact sensitive information like tokens and private URLs when sharing logs.