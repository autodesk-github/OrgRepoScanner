# GitHub Organization Migration Script – User Guide

## 1. **Prerequisites**

- **Python 3.8+** installed on your system. (Use HomeBrew on Mac or Choclatey on Windows and Python Virtual Enviroments)
- **PowerShell Core (`pwsh`)** installed (for running migration scripts on macOS/Linux).
- **Required Python packages:**  
  Install with:
  ```sh
  pip install python-dotenv PyGithub tqdm
  ```
- **GitHub App credentials** (App ID, private key, installation ID) for both source and destination GitHub organizations.
- **GitHub Personal Access Tokens** for the GEI tool. One for Source (GH_SOURCE_PAT) and one for Destination (GH_PAT)
- **.env file** in your project directory with all required environment variables set (see below).

---

## 2. **Environment Setup**

Create a .env file in your project root with the following variables:

```env
# Source GitHub (Enterprise or github.com)
source_Git=https://your-source-github-instance/api/v3
GITHUB_APP_ID=your_source_app_id
private_key_path=path/to/your/source-private-key.pem
GITHUB_INSTALLATION_ID=your_source_installation_id

# Destination GitHub (Enterprise or github.com)
destination_Git=https://your-destination-github-instance/api/v3
GITHUB_APP_ID_destination=your_dest_app_id
private_key_path_destination=path/to/your/dest-private-key.pem
GITHUB_INSTALLATION_ID_destination=your_dest_installation_id
```

**Note:**  
- Use the correct API URLs for GitHub Enterprise (usually ends with `/api/v3`).
- Do **not** use quotes around values.

---

## 3. **Running the Script**

From your project directory, run:

```sh
python CleanUp.py
```

---

## 4. **Main Menu Options**

After authentication, you’ll see a menu like:

```
What do you want to do?
1. CreateOrgRepoList
2. ConvertForGEI
3. Migrate
4. TestDestList
5. WebhookSync
6. ArchiveSourceRepoList
7. ArchiveDestRepoList
8. DeleteDestRepoList
9. Exit
```

**Choose an option by entering its number.**

Options are in descending order of operation. Running them in order should be enough to move 90% of orgs to Git Cloud.

---

## 5. **Workflow Steps**

### **A. CreateOrgRepoList**
- **Purpose:** Fetches all repos from the source org, checks for LFS and webhooks, and writes repoList.csv, LFSList.csv, and WebhookList.csv.
- **How:**  
  Select `CreateOrgRepoList` and wait for processing to finish.
- **Features:**  
  - **Automated Skipping:** The script automatically sets a `skip` flag in `repoList.csv` for repositories that are **archived** or use **Git LFS**. These repositories are excluded from migration scripts and flagged for manual review. Flag can also be set manually.
  - **Webhook and LFS Reporting:** If a repository has webhooks, details are added to `WebhookList.csv`. If a repository uses LFS, its name is added to `LFSList.csv` for manual migration tracking.
  - **Enhanced repoList.csv Output:**  
    The generated `repoList.csv` includes:
    - `org`: Organization name
    - `name`: Repository name
    - `traget_name`: Target name for migration (org_repo)
    - `skip`: `True` if repo is archived or uses LFS, otherwise `False`
    - `archived`: Whether the repo is archived
    - `LFS`: Whether the repo uses Git LFS
    - `Webhooks`: Whether the repo has webhooks

    **Example:**

    | org   | name   | traget_name | skip  | archived | LFS   | Webhooks |
    |-------|--------|-------------|-------|----------|-------|----------|
    | myorg | repo1  | myorg_repo1 | False | False    | False | True     |
    | myorg | repo2  | myorg_repo2 | True  | True     | False | False    |
    | myorg | repo3  | myorg_repo3 | True  | False    | True  | False    |

    Only repositories with `skip=False` are included in migration scripts.  
    `WebhookList.csv` and `LFSList.csv` are generated as needed for further manual actions.

### **B. ConvertForImport**
- **Purpose:** Generates a PowerShell migration script (migrate.ps1) from repoList.csv.
- **How:**  
  Select `ConvertForGEI`. This may take some time.

### **C. Migrate**
- **Purpose:** Runs the migration script using PowerShell Core.
- **How:**  
  Select `Migrate`.  
  Ensure `pwsh` is installed and available in your PATH.

### **D. TestDestination**
- **Purpose:** Lists all repositories in the destination organization. Visual check for completed migration.
- **How:**  
  Select `TestDestList`.

### **E. WebhookSync**
- **Purpose:** Syncs webhooks from source to destination repos using WebhookList.csv.
- **How:**  
  Select `WebhookSync`.

### **F. ArchiveSourceRepoList**
- **Purpose:** Archives all source repos listed in repoList.csv.
- **How:**  
  Select `ArchiveSourceRepoList`.

### **G. ArchiveDestRepoList**
- **Purpose:** Archives all destination repos matching a keyword (you will be prompted).
- **How:**  
  Select `ArchiveDestRepoList` and enter a keyword when prompted.

### **H. DeleteDestRepoList**
- **Purpose:** Deletes all destination repos matching a keyword (you will be prompted).
- **How:**  
  Select `DeleteDestRepoList` and enter a keyword when prompted.  
  **Warning:** This is destructive!
  
### **I. Exit**
- **Purpose:** Exits the script.

---

## 6. **Resuming a Session**

If repoList.csv exists, the script will resume using the existing repo list and skip re-fetching from GitHub. Unless you rerun CreateOrgRepoList, this is to prevent hiting the API Limit.
If the script dies in the middle of any step restarting it will check what exists and restart from where it left off.

---

## 7. **Troubleshooting**

- **Authentication Errors:**  
  Ensure your .env values are correct and your GitHub App is installed on both orgs with the right permissions.
- **401/403 Errors:**  
  Check SSO/SAML authorization for your token/app. (The app **should** automatically re-authenticate)
- **404 Errors:**  
  Confirm the repo exists and your app/token has access. Dont forget the SSO approval for keys. 
- **PowerShell Not Found:**  
  Install PowerShell Core (`pwsh`) and ensure it’s in your PATH.

---

## 8. **Tips**

- Always check the output for error messages—they will guide you to missing permissions, misconfigurations, or missing files.
- For destructive actions (archive/delete), double-check your keyword and repo list before proceeding.
- If you change your .env or credentials, restart the script.

---

## 9. **Support**

If you encounter issues, provide:
- The menu option you selected
- The error message/output
- Any relevant .env or configuration details (redact secrets!)

---

## **Git App Permsions**

For the migration script to work correctly, your **GitHub App** needs the following permissions on both the **source** and **destination** organizations:

---

## **Permissions**

| Permission Type      | Scope      | Access Level    | Why Needed                                 |
|----------------------|------------|-----------------|--------------------------------------------|
| Contents             | Repository | Read-only       | Read repo files, `.gitattributes`, etc.    |
| Metadata             | Repository | Read-only       | List and access repo metadata              |
| Administration       | Repository | Read & write    | Archive and delete repositories            |
| Webhooks             | Repository | Read & write    | Read and sync webhooks                     |
| Administration       | Organization | Read-only     | List org repos                             |
| Members              | Organization | Read-only     | (Optional) Read org members                |
| Repository deletion  | Repository | Special grant   | Delete repos (must be checked at install)  |

---

## **How to Set These Permissions**

1. **Go to your GitHub App settings** (on github.com or your Enterprise instance).
2. Under **Permissions & events**, set the above permissions.
3. When installing the app on an organization, ensure you check the box for **Repository deletion** if you want to allow deletes.
4. Make sure the app is installed on both the source and destination organizations.

---

**Note:**  
If you only want to migrate, archive, and sync webhooks (not delete), you can skip the "Repository deletion" permission.
