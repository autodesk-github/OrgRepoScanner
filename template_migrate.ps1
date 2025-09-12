#!/usr/bin/env pwsh

# =========== Created with CLI version 1.15.0 ===========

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
    Write-Error "GH_PAT environment variable must be set to a valid GitHub Personal Access Token with the appropriate scopes. For more information see https://docs.github.com/en/migrations/using-github-enterprise-importer/preparing-to-migrate-with-github-enterprise-importer/managing-access-for-github-enterprise-importer#creating-a-personal-access-token-for-github-enterprise-importer"
    exit 1
} else {
    Write-Host "GH_PAT environment variable is set and will be used to authenticate to GitHub."
}

$Succeeded = 0
$Failed = 0
$RepoMigrations = [ordered]@{}

# =========== Organization: Mig-testing-ad ===========

# === Queuing repo migrations ===
$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "Mig-testing-ad" --source-repo "BeboTest" --github-target-org "autodesk-test" --target-repo "BeboTest" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["BeboTest"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "Mig-testing-ad" --source-repo "Bebo" --github-target-org "autodesk-test" --target-repo "Bebo" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["Bebo"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "Mig-testing-ad" --source-repo "testBebo2" --github-target-org "autodesk-test" --target-repo "testBebo2" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["testBebo2"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "Mig-testing-ad" --source-repo "testBebo1" --github-target-org "autodesk-test" --target-repo "testBebo1" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["testBebo1"] = $MigrationID

$MigrationID = ExecAndGetMigrationID { gh gei migrate-repo --github-source-org "Mig-testing-ad" --source-repo "testBebo" --github-target-org "autodesk-test" --target-repo "testBebo" --ghes-api-url "https://git-migration.autodesk.com/api/v3" --queue-only --target-repo-visibility internal }
$RepoMigrations["testBebo"] = $MigrationID


# =========== Waiting for all migrations to finish for Organization: Mig-testing-ad ===========

if ($RepoMigrations["BeboTest"]) { gh gei wait-for-migration --migration-id $RepoMigrations["BeboTest"] }
if ($RepoMigrations["BeboTest"] -and $lastexitcode -eq 0) { $Succeeded++ } else { $Failed++ }

if ($RepoMigrations["Bebo"]) { gh gei wait-for-migration --migration-id $RepoMigrations["Bebo"] }
if ($RepoMigrations["Bebo"] -and $lastexitcode -eq 0) { $Succeeded++ } else { $Failed++ }

if ($RepoMigrations["testBebo2"]) { gh gei wait-for-migration --migration-id $RepoMigrations["testBebo2"] }
if ($RepoMigrations["testBebo2"] -and $lastexitcode -eq 0) { $Succeeded++ } else { $Failed++ }

if ($RepoMigrations["testBebo1"]) { gh gei wait-for-migration --migration-id $RepoMigrations["testBebo1"] }
if ($RepoMigrations["testBebo1"] -and $lastexitcode -eq 0) { $Succeeded++ } else { $Failed++ }

if ($RepoMigrations["testBebo"]) { gh gei wait-for-migration --migration-id $RepoMigrations["testBebo"] }
if ($RepoMigrations["testBebo"] -and $lastexitcode -eq 0) { $Succeeded++ } else { $Failed++ }


Write-Host =============== Summary ===============
Write-Host Total number of successful migrations: $Succeeded
Write-Host Total number of failed migrations: $Failed

if ($Failed -ne 0) {
    exit 1
}


