#!/usr/bin/env pwsh

# =========== Generated Migration Script ===========

function ExecAndGetMigrationID {
    param (
        [scriptblock]$ScriptBlock
    )
    $MigrationID = & @ScriptBlock | ForEach-Object {
        Write-Host $_
        $_
    } | Select-String -Pattern "\(ID: (.+)\)" | ForEach-Object { $_.matches.groups[1] }
    return $MigrationID
}

if (-not $env:GH_PAT) {
    Write-Error "GH_PAT environment variable must be set to a valid GitHub Personal Access Token with the appropriate scopes."
    exit 1
} else {
    Write-Host "GH_PAT environment variable is set and will be used to authenticate to GitHub."
}

$Succeeded = 0
$Failed = 0
$RepoMigrations = [ordered]@{}

# =========== Organization: github-solutions ===========
# === Queuing repo migrations ===
$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "GH-Auditor-Actions-enabled" --github-target-org "autodesk-test" --target-repo "github-solutions_GH-Auditor-Actions-enabled" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["GH-Auditor-Actions-enabled"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "suspenders-actions" --github-target-org "autodesk-test" --target-repo "github-solutions_suspenders-actions" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["suspenders-actions"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "create-github-app-token" --github-target-org "autodesk-test" --target-repo "github-solutions_create-github-app-token" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["create-github-app-token"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "lawyer-2.0" --github-target-org "autodesk-test" --target-repo "github-solutions_lawyer-2.0" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["lawyer-2.0"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "AuditLogReviewer" --github-target-org "autodesk-test" --target-repo "github-solutions_AuditLogReviewer" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["AuditLogReviewer"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "wongw-one-on-ones-action" --github-target-org "autodesk-test" --target-repo "github-solutions_wongw-one-on-ones-action" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["wongw-one-on-ones-action"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "GHES-scripts" --github-target-org "autodesk-test" --target-repo "github-solutions_GHES-scripts" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["GHES-scripts"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "hubble-actionized" --github-target-org "autodesk-test" --target-repo "github-solutions_hubble-actionized" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["hubble-actionized"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "hughest-one-on-ones-action" --github-target-org "autodesk-test" --target-repo "github-solutions_hughest-one-on-ones-action" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["hughest-one-on-ones-action"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "arc-runner-test" --github-target-org "autodesk-test" --target-repo "github-solutions_arc-runner-test" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["arc-runner-test"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "usher" --github-target-org "autodesk-test" --target-repo "github-solutions_usher" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["usher"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "github-actions-test" --github-target-org "autodesk-test" --target-repo "github-solutions_github-actions-test" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["github-actions-test"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "arc-demo" --github-target-org "autodesk-test" --target-repo "github-solutions_arc-demo" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["arc-demo"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "license-manager" --github-target-org "autodesk-test" --target-repo "github-solutions_license-manager" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["license-manager"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "github-solutions" --source-repo "waiter-bash-actions-enabled" --github-target-org "autodesk-test" --target-repo "github-solutions_waiter-bash-actions-enabled" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["waiter-bash-actions-enabled"] = $MigrationID


# =========== Waiting for all migrations to finish ===========

foreach ($Repo in $RepoMigrations.Keys) {
    if ($RepoMigrations[$Repo]) {
        gh gei wait-for-migration --migration-id $RepoMigrations[$Repo]
        if ($lastexitcode -eq 0) {
            $Succeeded++
        } else {
            $Failed++
        }
    }
}

Write-Host =============== Summary ===============
Write-Host Total number of successful migrations: $Succeeded
Write-Host Total number of failed migrations: $Failed

if ($Failed -ne 0) {
    exit 1
}
