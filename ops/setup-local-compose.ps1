<#
.SYNOPSIS
Creates ignored, synthetic local inputs for the ExpensePilot Compose stack.

.DESCRIPTION
This script never overwrites an existing .env.production or secret file. It
generates random values only for missing files, protects newly-created files
with a current-user-only Windows ACL where supported, and refuses the known
valuable local database name. It does not start or stop Docker services.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $root
function Test-CurrentUserOnlyAcl([string]$Path) {
    try {
        $currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        $rules = @((Get-Acl -LiteralPath $Path).Access)
        if ($rules.Count -eq 0) { return $false }
        foreach ($rule in $rules) {
            $ruleSid = $rule.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
            if ($ruleSid -ne $currentSid -or $rule.AccessControlType -ne [Security.AccessControl.AccessControlType]::Allow) {
                return $false
            }
        }
        return $true
    } catch {
        return $false
    }
}
function Protect-LocalPath([string]$Path, [bool]$IsDirectory) {
    try {
        $acl = Get-Acl -LiteralPath $Path
        $acl.SetAccessRuleProtection($true, $false)
        foreach ($rule in @($acl.Access)) { [void]$acl.RemoveAccessRuleAll($rule) }
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
        if ($IsDirectory) {
            $access = [Security.AccessControl.FileSystemAccessRule]::new($identity, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        } else {
            $access = [Security.AccessControl.FileSystemAccessRule]::new($identity, 'FullControl', 'Allow')
        }
        $acl.AddAccessRule($access)
        Set-Acl -LiteralPath $Path -AclObject $acl
        return Test-CurrentUserOnlyAcl $Path
    } catch {
        return Test-CurrentUserOnlyAcl $Path
    }
}
try {
    $examplePath = Join-Path $root '.env.production.example'
    $envPath = Join-Path $root '.env.production'
    $secretDir = Join-Path $root '.secrets'

    if (-not (Test-Path -LiteralPath $examplePath -PathType Leaf)) {
        throw 'Required .env.production.example is missing.'
    }
    if (-not (Test-Path -LiteralPath $envPath -PathType Leaf)) {
        Copy-Item -LiteralPath $examplePath -Destination $envPath
        Write-Output 'Created ignored local environment file from the example.'
    } else {
        Write-Output 'Preserved existing .env.production without changes.'
    }

    $envLines = Get-Content -LiteralPath $envPath
    $values = @{}
    foreach ($line in $envLines) {
        if ($line -match '^\s*([A-Z][A-Z0-9_]*)=(.*)$') {
            $values[$Matches[1]] = $Matches[2].Trim().Trim('"').Trim("'")
        }
    }
    $database = $values['POSTGRES_DB']
    if ([string]::IsNullOrWhiteSpace($database) -or $database -ieq 'expense_pilot') {
        throw 'POSTGRES_DB must name a disposable database and must not be expense_pilot. Update the local environment file explicitly.'
    }
    if ($values['POSTGRES_HOST'] -and $values['POSTGRES_HOST'] -notin @('postgres', 'localhost', '127.0.0.1')) {
        throw 'The local Compose environment points to an unrecognized database host; refusing to proceed.'
    }

    if (-not (Test-Path -LiteralPath $secretDir -PathType Container)) {
        New-Item -ItemType Directory -Path $secretDir | Out-Null
    }
    $aclProtected = Protect-LocalPath $envPath $false
    if (-not (Protect-LocalPath $secretDir $true)) { $aclProtected = $false }

    $secretKeys = @(
        'POSTGRES_BOOTSTRAP_PASSWORD_FILE',
        'POSTGRES_RUNTIME_PASSWORD_FILE',
        'POSTGRES_MIGRATION_PASSWORD_FILE',
        'REDIS_PASSWORD_FILE',
        'JWT_SECRET_FILE'
    )
    $requiredFiles = [System.Collections.Generic.List[string]]::new()
    foreach ($key in $secretKeys) {
        $relativePath = $values[$key]
        if ([string]::IsNullOrWhiteSpace($relativePath)) {
            throw "Required secret path setting $key is missing from .env.production."
        }
        $fullPath = [IO.Path]::GetFullPath((Join-Path $root $relativePath))
        if (-not $fullPath.StartsWith($root + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
            throw "Secret path setting $key must resolve inside the repository's ignored local secret directory."
        }
        if (-not (Test-Path -LiteralPath $fullPath -PathType Leaf)) {
            $bytes = [byte[]]::new(48)
            $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
            try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
            $value = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
            [IO.File]::WriteAllText($fullPath, $value, [Text.UTF8Encoding]::new($false))
            Write-Output "Created missing local secret file for $key."
        }
        if (-not (Protect-LocalPath $fullPath $false)) {
            $aclProtected = $false
            Write-Warning "Could not verify current-user-only Windows ACLs for a local secret file ($key)."
        }
        $requiredFiles.Add($fullPath)
    }

    foreach ($path in @('.env.production', '.secrets')) {
        git check-ignore --quiet -- $path
        if ($LASTEXITCODE -ne 0) { throw "$path is not ignored by Git." }
    }
    foreach ($file in $requiredFiles) {
        git check-ignore --quiet -- $file
        if ($LASTEXITCODE -ne 0) { throw "Git does not ignore a required secret path: $([IO.Path]::GetFileName($file))" }
    }
    foreach ($file in $requiredFiles) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw 'A configured secret file is missing.' }
        if ((Get-Item -LiteralPath $file).Length -le 0) { throw "A configured secret file is empty: $([IO.Path]::GetFileName($file))" }
    }

    Write-Output "Local Compose inputs are present for disposable database '$database'; secret values were not displayed."
    if ($aclProtected) {
        Write-Output 'Secret file ACLs are restricted to the current Windows user.'
    } else {
        Write-Warning 'Windows ACLs could not be restricted in this environment; review filesystem permissions before using this setup on a shared machine.'
    }
    Write-Output 'Review the local environment file before running Compose. This script did not start services.'
} finally {
    Pop-Location
}
