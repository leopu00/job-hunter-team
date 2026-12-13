$ErrorActionPreference = 'Stop'
# The catch must be exercised under the two Windows interpreters, including
# the second-failure throw; a full run without an ACL failure cannot prove it.
foreach ($engine in 'powershell', 'pwsh') {
  $major = if ($engine -eq 'powershell') { 5 } else { 7 }
  Get-Command $engine -ErrorAction Stop | Out-Null
  & $engine -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'windows-config-acl-diagnostic-selftest.ps1') -ExpectedMajor $major
  if ($LASTEXITCODE -ne 0) { throw "ACL diagnostic regression failed under $engine (exit $LASTEXITCODE)" }
}
$root = Join-Path $env:RUNNER_TEMP ("jht-acl-selftest-" + [guid]::NewGuid().ToString('N'))
. (Join-Path $PSScriptRoot 'windows-private-acl.ps1')
New-Item -ItemType Directory -Path $root -Force | Out-Null

function Get-JhtAclProcessSnapshot {
  # A child that E03 left alive is the useful suspect here.  Do not log its
  # command line: a real runner can have unrelated secrets in it.
  return @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | ForEach-Object {
    [pscustomobject]@{
      ProcessId = $_.ProcessId
      ParentProcessId = $_.ParentProcessId
      Name = $_.Name
      ExecutablePath = $_.ExecutablePath
      CreationDate = $_.CreationDate
    }
  })
}

function Write-JhtAclNodeDiagnostic {
  param([Parameter(Mandatory)][string]$Path)
  try {
    $acl = Get-Acl -LiteralPath $Path -ErrorAction Stop
    Write-Host "ACL_REPAIR_NODE path=$Path owner=$($acl.Owner) protected=$($acl.AreAccessRulesProtected)"
    foreach ($rule in @($acl.Access)) {
      Write-Host "ACL_REPAIR_ACE path=$Path identity=$($rule.IdentityReference.Value) type=$($rule.AccessControlType) rights=$($rule.FileSystemRights) inherited=$($rule.IsInherited)"
    }
  } catch {
    Write-Host "ACL_REPAIR_NODE_UNREADABLE path=$Path error=$($_.Exception.GetType().FullName): $($_.Exception.Message)"
  }
}

function Write-JhtAclRepairFailure {
  param(
    [Parameter(Mandatory)][string]$Path,
    [Parameter(Mandatory)]$Failure,
    [Parameter(Mandatory)][object[]]$BaselineProcesses,
    [Parameter(Mandatory)][int]$Attempt
  )
  $message = $Failure.Exception.Message
  Write-Host "ACL_REPAIR_FAILURE attempt=$Attempt type=$($Failure.Exception.GetType().FullName) message=$message"
  $failedPath = [string]$Failure.TargetObject
  if (-not $failedPath -or -not (Test-Path -LiteralPath $failedPath -ErrorAction SilentlyContinue)) {
    $pathMatch = [regex]::Match($message, "(?i)(?:path|directory) '([^']+)'")
    $failedPath = if ($pathMatch.Success) { $pathMatch.Groups[1].Value } else { $Path }
  }
  # Start at the refused node and retain enough ancestry to show whether the
  # repair made the parent unreadable before it reached the child.
  $node = $failedPath
  while ($node) {
    Write-JhtAclNodeDiagnostic -Path $node
    if ($node -ieq $Path) { break }
    $parent = Split-Path -LiteralPath $node
    if (-not $parent -or $parent -ieq $node) { break }
    $node = $parent
  }
  $baselineIds = @($BaselineProcesses | ForEach-Object { $_.ProcessId })
  $remaining = @(Get-JhtAclProcessSnapshot | Where-Object { $baselineIds -notcontains $_.ProcessId })
  if ($remaining.Count -eq 0) {
    Write-Host 'ACL_REPAIR_E03_PROCESSES none'
  } else {
    foreach ($process in $remaining) {
      Write-Host "ACL_REPAIR_E03_PROCESS pid=$($process.ProcessId) parent=$($process.ParentProcessId) name=$($process.Name) created=$($process.CreationDate) image=$($process.ExecutablePath)"
    }
  }
}

function Invoke-ProtectJhtHomeAclWithDiagnosis {
  param([Parameter(Mandatory)][string]$Path, [Parameter(Mandatory)][object[]]$BaselineProcesses)
  for ($attempt = 1; $attempt -le 2; $attempt++) {
    try {
      Protect-JhtHomeAcl -Path $Path
      if ($attempt -eq 2) { Write-Host 'ACL_REPAIR_RETRY_PASS attempt=2' }
      return
    } catch {
      # The hosted runner gives no stable typed access-denied exception here:
      # diagnose, then retry every failure once rather than hiding a transient.
      Write-JhtAclRepairFailure -Path $Path -Failure $_ -BaselineProcesses $BaselineProcesses -Attempt $attempt
      if ($attempt -eq 2) { throw }
      Write-Host 'ACL_REPAIR_RETRY attempt=2 after_ms=750'
      Start-Sleep -Milliseconds 750
    }
  }
}
try {
  $owner = [Security.Principal.WindowsIdentity]::GetCurrent().Name
  $foreign = New-Object System.Security.Principal.SecurityIdentifier('S-1-5-32-545')
  foreach ($script in @('install.ps1', 'jht-wrapper.ps1', 'windows-private-acl.ps1', 'windows-config-acl-selftest.ps1')) {
    $path = Join-Path $PSScriptRoot $script
    [void][scriptblock]::Create((Get-Content -LiteralPath $path -Raw))
  }
  $a = Get-FileHash (Join-Path $PSScriptRoot 'install.ps1') -Algorithm SHA256
  $b = Get-FileHash (Join-Path $PSScriptRoot '..\web\public\install.ps1') -Algorithm SHA256
  if ($a.Hash -ne $b.Hash) { throw 'public installer is not byte-identical to scripts/install.ps1' }
  $standalone = Join-Path $root 'standalone-install.ps1'
  Copy-Item (Join-Path $PSScriptRoot 'install.ps1') $standalone
  if (Test-Path (Join-Path $root 'windows-private-acl.ps1')) { throw 'standalone fixture unexpectedly has helper' }
  $tokens = $null; $errors = $null
  $ast = [System.Management.Automation.Language.Parser]::ParseFile($standalone, [ref]$tokens, [ref]$errors)
  if ($errors.Count) { throw "standalone parse failed: $($errors[0])" }
  # SEC-09 P1-2: a link left in the folder is neither changed nor entered. The folder a junction points at, outside the
  # mounts, keeps its ACL (inheritance on, nothing removed), and so does what is in it; the folder itself is made private.
  function Assert-LinkIsLeftAlone {
    param([Parameter(Mandatory)][string]$Which)
    $linkHome = Join-Path $root "link-home-$Which"
    $outside = Join-Path $root "outside-the-home-$Which"
    New-Item -ItemType Directory -Path $linkHome, $outside, (Join-Path $linkHome 'sub\deeper\deepest') -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $outside 'kept.txt') -Value 'kept'
    Set-Content -LiteralPath (Join-Path $linkHome 'sub\plain.txt') -Value 'plain'
    Set-Content -LiteralPath (Join-Path $linkHome 'sub\deeper\more.txt') -Value 'more'
    Set-Content -LiteralPath (Join-Path $linkHome 'sub\deeper\deepest\last.txt') -Value 'last'
    New-Item -ItemType Junction -Path (Join-Path $linkHome 'junction') -Target $outside | Out-Null
    New-Item -ItemType Junction -Path (Join-Path $linkHome 'sub\deep-junction') -Target $outside | Out-Null
    $acl = Get-Acl -LiteralPath $linkHome
    $acl.SetAccessRuleProtection($true, $false)
    $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule($foreign, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')))
    Set-JhtAccessControl -Path $linkHome -Acl $acl
    # what the junctions point at is measured AFTER the fixture is set up: only what Protect-JhtHomeAcl does is on trial
    $before = (Get-Acl -LiteralPath $outside).Sddl
    $beforeFile = (Get-Acl -LiteralPath (Join-Path $outside 'kept.txt')).Sddl
    Protect-JhtHomeAcl -Path $linkHome
    # a file one level down, and folders and files two and three levels down: all of them made private
    foreach ($made in @($linkHome, (Join-Path $linkHome 'sub'), (Join-Path $linkHome 'sub\plain.txt'), (Join-Path $linkHome 'sub\deeper'),
                        (Join-Path $linkHome 'sub\deeper\more.txt'), (Join-Path $linkHome 'sub\deeper\deepest'), (Join-Path $linkHome 'sub\deeper\deepest\last.txt'))) {
      if (-not (Test-PrivateJhtHomeAcl -Path $made)) {
        # what the node holds, to read the failure from the log of the runner
        $held = Get-Acl -LiteralPath $made
        Write-Host "ACL_LINK_NODE which=${Which} path=$made protected=$($held.AreAccessRulesProtected) owner=$($held.Owner)"
        foreach ($rule in $held.Access) { Write-Host "ACL_LINK_RULE identity=$($rule.IdentityReference) type=$($rule.AccessControlType) inherited=$($rule.IsInherited) rights=$($rule.FileSystemRights)" }
        throw "${Which}: not made private: $made"
      }
    }
    if ((Get-Acl -LiteralPath $outside).Sddl -ne $before) { throw "${Which}: the ACL of the folder a junction points at was rewritten" }
    if ((Get-Acl -LiteralPath (Join-Path $outside 'kept.txt')).Sddl -ne $beforeFile) { throw "${Which}: the ACL of a file behind a junction was rewritten" }
    if ((Get-Acl -LiteralPath $outside).AreAccessRulesProtected) { throw "${Which}: the folder a junction points at lost its inheritance" }
    Write-Host "ACL_LINK_LEFT_ALONE $Which"
  }
  Assert-LinkIsLeftAlone -Which 'helper'
  foreach ($installerFunctionName in @('Set-JhtAccessControl', 'Protect-JhtHomeAcl', 'Set-JhtNodeOwner')) {
    $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $installerFunctionName }, $true)
    if (-not $fn) { throw "standalone $installerFunctionName function missing" }
    . ([scriptblock]::Create($fn.Extent.Text))
  }
  $standaloneFixture = Join-Path $root 'standalone-fixture'
  New-Item -ItemType Directory -Path $standaloneFixture -Force | Out-Null
  $foreignRule = New-Object System.Security.AccessControl.FileSystemAccessRule($foreign, 'FullControl', 'Allow')
  $standaloneAcl = Get-Acl $standaloneFixture; $standaloneAcl.SetAccessRuleProtection($true, $false); $standaloneAcl.AddAccessRule($foreignRule); Set-Acl $standaloneFixture $standaloneAcl
  Protect-JhtHomeAcl -Path $standaloneFixture
  if (-not (Test-PrivateJhtHomeAcl -Path $standaloneFixture)) { throw 'standalone inline ACL repair failed' }
  Assert-LinkIsLeftAlone -Which 'installer'

  # E03 CLEAN_START: exercise the real installer function with exact repository
  # bytes, then run the installed wrapper far enough to observe Docker. This is
  # deliberately stronger than checking that three destination paths exist:
  # the regression was a syntactically valid install whose first `jht up`
  # failed while dot-sourcing an omitted sibling helper.
  $beforeCleanStartProcesses = Get-JhtAclProcessSnapshot
  $getRuntimeFiles = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Get-RuntimeFiles' }, $true)
  if (-not $getRuntimeFiles) { throw 'standalone Get-RuntimeFiles function missing' }
  . ([scriptblock]::Create($getRuntimeFiles.Extent.Text))
  function Write-Step { param([int]$N, [int]$Total, [string]$Title) }
  function Write-JhtPhase { param([string]$Id) }
  function Write-Info { param([string]$Msg) }
  function Write-Ok { param([string]$Msg) }
  function Write-Dry { param([string]$Cmd) throw "unexpected dry run: $Cmd" }
  function Write-Fail { param([string]$Msg) throw $Msg }
  # What Get-RuntimeFiles calls before it writes anything and when the Podman setup ends: the installer's own functions,
  # taken from the real file. The preflight asks for winget when no Podman is installed; this runner has neither, and
  # the enabler is replaced below by a fixture, so a stand-in winget lets it pass: what winget does is not on trial here.
  foreach ($installerFunctionName in @('Get-JhtTextLanguage', 'Ts', 'Tsf', 'Get-InstallerTextTable', 'Write-JhtProblem', 'Remove-JhtCreatedEmptyDirs', 'Show-PodmanSetupProblem', 'Test-JhtDownloadedRuntimeScripts')) {
    $fn = $ast.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $installerFunctionName }, $true)
    if (-not $fn) { throw "standalone $installerFunctionName function missing" }
    . ([scriptblock]::Create($fn.Extent.Text))
  }
  function winget { throw 'the clean-start fixture must not run winget' }
  function Invoke-Action {
    param([scriptblock]$Block, [string]$Description)
    & $Block
  }
  function Get-File {
    param([string]$Url, [string]$Dest)
    $source = switch -Wildcard ($Url) {
      '*/docker-compose.yml' { Join-Path $PSScriptRoot '..\docker-compose.yml'; break }
      '*/docker-compose.podman.yml' { Join-Path $PSScriptRoot '..\docker-compose.podman.yml'; break }
      '*/scripts/jht-wrapper.ps1' { Join-Path $PSScriptRoot 'jht-wrapper.ps1'; break }
      '*/scripts/windows-private-acl.ps1' { Join-Path $PSScriptRoot 'windows-private-acl.ps1'; break }
      '*/scripts/enable-podman-windows-runtime.ps1' { Join-Path $PSScriptRoot 'enable-podman-windows-runtime.ps1'; break }
      '*/scripts/configure-podman-windows-network.ps1' { Join-Path $PSScriptRoot 'configure-podman-windows-network.ps1'; break }
      '*/scripts/podman-machine-bridge.ps1' { Join-Path $PSScriptRoot 'podman-machine-bridge.ps1'; break }
      '*/scripts/jht-integration.ps1' { Join-Path $PSScriptRoot 'jht-integration.ps1'; break }
      '*/scripts/jht-tools.ps1' { Join-Path $PSScriptRoot 'jht-tools.ps1'; break }
      '*/scripts/wsl-interop-connect-proxy.py' { Join-Path $PSScriptRoot 'wsl-interop-connect-proxy.py'; break }
      default { throw "unexpected clean-start URL: $Url" }
    }
    Copy-Item -LiteralPath $source -Destination $Dest
  }
  function Invoke-PodmanRuntimeEnabler {
    param([Parameter(Mandatory)][string]$ScriptPath)
    $scripts = Split-Path -Parent $ScriptPath
    $stage = Split-Path -Parent $scripts
    Copy-Item -LiteralPath (Join-Path $stage 'docker-compose.yml') -Destination (Join-Path $RuntimeDir 'docker-compose.yml') -Force
    Copy-Item -LiteralPath (Join-Path $stage 'docker-compose.podman.yml') -Destination (Join-Path $RuntimeDir 'docker-compose.podman.yml') -Force
    Copy-Item -LiteralPath (Join-Path $scripts 'jht-wrapper.ps1') -Destination (Join-Path $BinDir 'jht.ps1') -Force
    Copy-Item -LiteralPath (Join-Path $scripts 'windows-private-acl.ps1') -Destination (Join-Path $BinDir 'windows-private-acl.ps1') -Force
    Copy-Item -LiteralPath (Join-Path $scripts 'podman-machine-bridge.ps1') -Destination (Join-Path $BinDir 'podman-machine-bridge.ps1') -Force
    # The host script that came after the main manifest, and the manifest of its own (the real enabler writes both).
    Copy-Item -LiteralPath (Join-Path $scripts 'jht-integration.ps1') -Destination (Join-Path $RuntimeDir 'jht-integration.ps1') -Force
    $integrationDigest = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $RuntimeDir 'jht-integration.ps1')).Hash.ToLowerInvariant()
    Copy-Item -LiteralPath (Join-Path $scripts 'jht-tools.ps1') -Destination (Join-Path $RuntimeDir 'jht-tools.ps1') -Force
    $toolsDigest = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $RuntimeDir 'jht-tools.ps1')).Hash.ToLowerInvariant()
    [IO.File]::WriteAllText((Join-Path $RuntimeDir '.runtime-helpers'), "jht-integration.ps1=$integrationDigest`njht-tools.ps1=$toolsDigest`n", [Text.UTF8Encoding]::new($false))
    New-Item -ItemType Directory -Path $RuntimeShimDir -Force | Out-Null
    [IO.File]::WriteAllText((Join-Path $RuntimeDir 'container-runtime'), "podman`n", [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $RuntimeDir 'podman-machine'), "jht-podman`n", [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllText((Join-Path $RuntimeDir 'jht-container.service'), "fixture`n", [Text.UTF8Encoding]::new($false))
    [IO.File]::WriteAllBytes((Join-Path $RuntimeShimDir 'docker.exe'), [byte[]](0))
    $entries = [ordered]@{
      'docker-compose.yml' = (Join-Path $RuntimeDir 'docker-compose.yml')
      'jht-wrapper.ps1' = (Join-Path $BinDir 'jht.ps1')
      'docker-compose.podman.yml' = (Join-Path $RuntimeDir 'docker-compose.podman.yml')
      'docker.exe' = (Join-Path $RuntimeShimDir 'docker.exe')
      'container-runtime' = (Join-Path $RuntimeDir 'container-runtime')
      'podman-machine' = (Join-Path $RuntimeDir 'podman-machine')
      'jht-container.service' = (Join-Path $RuntimeDir 'jht-container.service')
      'windows-private-acl.ps1' = (Join-Path $BinDir 'windows-private-acl.ps1')
      'podman-machine-bridge.ps1' = (Join-Path $BinDir 'podman-machine-bridge.ps1')
    }
    $manifestText = "version=1`n"
    foreach ($name in $entries.Keys) {
      $digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $entries[$name]).Hash.ToLowerInvariant()
      $manifestText += "$name=$digest`n"
    }
    [IO.File]::WriteAllText((Join-Path $RuntimeDir '.runtime-integrity'), $manifestText, [Text.UTF8Encoding]::new($false))
  }

  $cleanRoot = Join-Path $root 'clean-start'
  $cleanProfile = Join-Path $cleanRoot 'profile'
  $cleanUserData = Join-Path $cleanProfile 'Documents\Job Hunter Team'
  $RuntimeDir = Join-Path $cleanRoot 'host-runtime'
  $RuntimeShimDir = Join-Path $RuntimeDir 'bin'
  $BinDir = Join-Path $cleanRoot 'bin'
  $ShimBin = Join-Path $BinDir 'shim'
  $JhtHome = Join-Path $cleanProfile '.jht'
  $RawBaseOverride = 'https://clean-start.invalid/revision'
  $Branch = 'clean-start-fixture'
  $TestChannel = $false
  $RuntimeImage = 'ghcr.io/leopu00/jht@sha256:1015e0ef3703553dd59f2d067591ee92e6b86e8136545db13a4a37ed67905261'
  $RuntimeImageDigest = 'sha256:1015e0ef3703553dd59f2d067591ee92e6b86e8136545db13a4a37ed67905261'
  $DryRun = $false
  $env:USERPROFILE = $cleanProfile
  $env:JHT_USER_DIR_HOST = $cleanUserData
  New-Item -ItemType Directory -Path $cleanProfile, $cleanUserData -Force | Out-Null
  Get-RuntimeFiles

  $installedWrapper = Join-Path $BinDir 'jht.ps1'
  $installedHelper = Join-Path $BinDir 'windows-private-acl.ps1'
  $manifest = Join-Path $RuntimeDir '.runtime-integrity'
  foreach ($installed in @($installedWrapper, $installedHelper, $manifest, (Join-Path $RuntimeDir 'docker-compose.yml'))) {
    if (-not (Test-Path -LiteralPath $installed -PathType Leaf)) { throw "clean-start artifact missing: $installed" }
  }
  if (Test-Path -LiteralPath (Join-Path $BinDir 'docker.exe')) {
    throw 'clean-start published the private docker shim on the user PATH'
  }
  if (-not (Test-Path -LiteralPath (Join-Path $RuntimeShimDir 'docker.exe') -PathType Leaf)) {
    throw 'clean-start private docker shim is missing from host-runtime'
  }
  $sourceHelperHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $PSScriptRoot 'windows-private-acl.ps1')).Hash.ToLowerInvariant()
  $installedHelperHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $installedHelper).Hash.ToLowerInvariant()
  $manifestValues = ConvertFrom-StringData (Get-Content -LiteralPath $manifest -Raw)
  if ($installedHelperHash -ne $sourceHelperHash -or $manifestValues.'windows-private-acl.ps1' -ne $installedHelperHash) {
    throw 'clean-start ACL helper bytes are not exactly attested'
  }
  $helpersManifest = ConvertFrom-StringData (Get-Content -LiteralPath (Join-Path $RuntimeDir '.runtime-helpers') -Raw)
  $sourceIntegrationHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $PSScriptRoot 'jht-integration.ps1')).Hash.ToLowerInvariant()
  $sourceToolsHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $PSScriptRoot 'jht-tools.ps1')).Hash.ToLowerInvariant()
  if ($helpersManifest.'jht-tools.ps1' -ne $sourceToolsHash -or $manifestValues.ContainsKey('jht-tools.ps1')) {
    throw 'clean-start jht-tools.ps1 is not exactly attested in the manifest of its own'
  }
  if ($helpersManifest.'jht-integration.ps1' -ne $sourceIntegrationHash -or $manifestValues.ContainsKey('jht-integration.ps1')) {
    throw 'clean-start host script bytes are not exactly attested in the manifest of their own'
  }
  $installedWrapperHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $installedWrapper).Hash.ToLowerInvariant()
  $installedCompose = Join-Path $RuntimeDir 'docker-compose.yml'
  $installedComposeHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $installedCompose).Hash.ToLowerInvariant()
  if ($manifestValues.'jht-wrapper.ps1' -ne $installedWrapperHash -or $manifestValues.'docker-compose.yml' -ne $installedComposeHash) {
    throw 'clean-start wrapper or compose bytes are not exactly attested'
  }

  # E03 exercises the legacy Docker-only ownership repair. The clean install
  # above is Podman, whose manifest deliberately has five additional attested
  # files. Merely overriding JHT_TEST_CONTAINER_RUNTIME would make that manifest
  # inconsistent and the wrapper would correctly fail closed before Docker.
  # Use the exact Docker manifest for this branch, then restore the installed
  # Podman manifest before E04 checks the app-facing contract.
  $podmanManifestBytes = [IO.File]::ReadAllBytes($manifest)
  $dockerManifestText = "version=1`ndocker-compose.yml=$installedComposeHash`njht-wrapper.ps1=$installedWrapperHash`nwindows-private-acl.ps1=$installedHelperHash`n"
  [IO.File]::WriteAllText($manifest, $dockerManifestText, [Text.UTF8Encoding]::new($false))
  Set-JhtNodeOwner -Path $manifest

  # Name the failed trust predicate instead of collapsing every native CI
  # failure into the wrapper's intentionally generic production error.
  $wrapperTokens = $null; $wrapperErrors = $null
  $wrapperAst = [System.Management.Automation.Language.Parser]::ParseFile($installedWrapper, [ref]$wrapperTokens, [ref]$wrapperErrors)
  if ($wrapperErrors.Count) { throw "installed wrapper parse failed: $($wrapperErrors[0])" }
  foreach ($functionName in @('Test-RuntimePathAuthority', 'Test-RuntimeAncestorsWithoutReparsePoint', 'Test-ProtectedRuntimeNode', 'Test-RuntimeDirectoryAcl')) {
    $functionAst = $wrapperAst.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $functionName }, $true)
    if (-not $functionAst) { throw "installed wrapper trust predicate missing: $functionName" }
    . ([scriptblock]::Create($functionAst.Extent.Text))
  }
  $ComposeFile = $installedCompose
  $RuntimeManifest = $manifest
  $WrapperPath = $installedWrapper
  $trustChecks = [ordered]@{
    path_authority = (Test-RuntimePathAuthority)
    runtime_ancestors = (Test-RuntimeAncestorsWithoutReparsePoint $RuntimeDir)
    wrapper_ancestors = (Test-RuntimeAncestorsWithoutReparsePoint $WrapperPath)
    runtime_node = (Test-ProtectedRuntimeNode $RuntimeDir -Directory)
    runtime_acl = (Test-RuntimeDirectoryAcl)
    compose_node = (Test-ProtectedRuntimeNode $ComposeFile)
    manifest_node = (Test-ProtectedRuntimeNode $RuntimeManifest)
    wrapper_node = (Test-ProtectedRuntimeNode $WrapperPath)
    helper_node = (Test-ProtectedRuntimeNode $installedHelper)
    podman_compose_node = (Test-ProtectedRuntimeNode (Join-Path $RuntimeDir 'docker-compose.podman.yml'))
    runtime_selection_node = (Test-ProtectedRuntimeNode (Join-Path $RuntimeDir 'container-runtime'))
    podman_machine_node = (Test-ProtectedRuntimeNode (Join-Path $RuntimeDir 'podman-machine'))
    container_unit_node = (Test-ProtectedRuntimeNode (Join-Path $RuntimeDir 'jht-container.service'))
    docker_shim_node = (Test-ProtectedRuntimeNode (Join-Path $RuntimeShimDir 'docker.exe'))
    command_shim_node = (Test-ProtectedRuntimeNode (Join-Path $BinDir 'jht.cmd'))
  }
  $failedTrustChecks = @($trustChecks.Keys | Where-Object { -not $trustChecks[$_] })
  if ($failedTrustChecks.Count) { throw "clean-start trust predicate failed: $($failedTrustChecks -join ', ')" }

  $fakeBin = Join-Path $cleanRoot 'fake-bin'
  $dockerLog = Join-Path $cleanRoot 'docker.log'
  New-Item -ItemType Directory -Path $fakeBin | Out-Null
  $dockerCmd = @"
@echo off
>>"$dockerLog" echo %*
if "%~1"=="run" (
  if not "%JHT_FAKE_REPAIR_EMPTY%"=="1" (
    echo mount_repaired /jht_home
    echo mount_repaired /jht_user
  )
)
exit /b 0
"@
  Set-Content -LiteralPath (Join-Path $fakeBin 'docker.cmd') -Value $dockerCmd -Encoding ASCII
  $env:PATH = "$fakeBin;$env:PATH"
  $env:JHT_HOME_HOST = $JhtHome
  $env:JHT_RUNTIME_DIR = $RuntimeDir
  $env:JHT_COMPOSE_FILE = Join-Path $RuntimeDir 'docker-compose.yml'
  $env:JHT_WRAPPER_PATH = $installedWrapper
  # Exercise the legacy Docker ACL branch explicitly. The production Windows
  # selection installed above is Podman and therefore never chowns DrvFS.
  $env:JHT_TEST_CONTAINER_RUNTIME = 'docker'
  $windowsPowerShell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
  $installerOutput = & $windowsPowerShell -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $standalone -DryRun -SkipOnboard -AllowUnsupportedPlatform 2>&1
  if ($LASTEXITCODE -ne 0) { throw "desktop noninteractive installer contract failed: $($installerOutput | Out-String)" }
  if (($installerOutput | Out-String) -match 'Launching the setup wizard') { throw 'desktop installer unexpectedly launched onboarding' }

  $env:JHT_FAKE_REPAIR_EMPTY = '1'
  $emptyRepairOutput = & $windowsPowerShell -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $installedWrapper up 2>&1
  $emptyRepairExit = $LASTEXITCODE
  Remove-Item Env:JHT_FAKE_REPAIR_EMPTY
  if ($emptyRepairExit -eq 0) { throw 'empty mount-repair output was accepted' }
  if (-not (Test-Path -LiteralPath $dockerLog -PathType Leaf)) {
    throw "empty mount-repair failed before reaching Docker: $($emptyRepairOutput | Out-String)"
  }
  $emptyRepairCalls = Get-Content -LiteralPath $dockerLog -Raw
  if ($emptyRepairCalls -match '(?m)^compose .* up -d\s*$') { throw 'empty mount-repair output reached compose up' }
  Clear-Content -LiteralPath $dockerLog

  $output = & $windowsPowerShell -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $installedWrapper up 2>&1
  $wrapperExit = $LASTEXITCODE
  if ($wrapperExit -ne 0) { throw "E03 clean-start wrapper failed before Docker: $($output | Out-String)" }
  $dockerCalls = Get-Content -LiteralPath $dockerLog -Raw
  # A mount whose host path has a space (Documents\Job Hunter Team) is quoted
  # whole, so the fake docker logs -v "...:/jht_user" with the quote last.
  $repairCall = [regex]::Match($dockerCalls, '(?m)^run .*--user 0:0 .*--cap-drop ALL .*--cap-add CHOWN .*--network none .*--security-opt no-new-privileges .*:/jht_home"? .*:/jht_user"? .*$')
  if (-not $repairCall.Success) { throw "E03 clean-start did not use the confined mount repair: $dockerCalls" }
  if ($dockerCalls -notmatch '(?m)^compose .* up -d\s*$') { throw "E03 clean-start did not reach docker compose up -d: $dockerCalls" }
  if ($repairCall.Index -gt $dockerCalls.IndexOf(' up -d')) { throw 'E03 clean-start reached compose up before mount repair' }

  # The fake compose deliberately returns no service id: the desktop must get
  # the exact eight-line, exit-zero inactive snapshot without starting again.
  # Why it is inactive goes to stderr, one line: kept apart, never in the eight.
  $snapshotStreams = @(& { $ErrorActionPreference = 'Continue'; & $windowsPowerShell -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $installedWrapper onboarding-snapshot 2>&1 })
  $snapshotCode = $LASTEXITCODE
  $snapshotOutput = @($snapshotStreams | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] } | ForEach-Object { "$_" })
  $snapshotReason = ($snapshotStreams | Where-Object { $_ -is [System.Management.Automation.ErrorRecord] } | ForEach-Object { "$_" }) -join "`n"
  if ($snapshotCode -ne 0) { throw "desktop onboarding snapshot failed: $($snapshotStreams | Out-String)" }
  if ($snapshotReason -notmatch '(?m)^onboarding_snapshot: container_not_found: ') {
    throw "desktop onboarding snapshot does not say why the container is not running: $snapshotReason"
  }
  $expectedSnapshot = @(
    'runtimeInstalled=1', 'containerRunning=0', 'providerConfigured=0', 'providerAuthenticated=0',
    'assistantWelcomed=0', 'assistantRunning=0', 'captainRunning=0', 'profileReady=0'
  )
  if (($snapshotOutput -join "`n") -ne ($expectedSnapshot -join "`n")) {
    throw "desktop onboarding snapshot schema changed: $($snapshotOutput | Out-String)"
  }
  [IO.File]::WriteAllBytes($manifest, $podmanManifestBytes)
  Set-JhtNodeOwner -Path $manifest
  Write-Host 'E03 CLEAN_START installer-helper-smoke PASS'

  # E04 MANIFEST: the desktop app trusts the runtime only when
  # .runtime-integrity has EXACTLY these keys (windows_runtime.rs,
  # wrapper_bundle_valid; runtime-image only in the test channel, absent here).
  # Checked twice: on the manifest the app reads after `up`, and on the one
  # Write-RuntimeManifest of the installed wrapper writes, which is the step
  # `upgrade` and the release bootstrap use to rewrite it. The rewrite goes to a
  # scratch file, so the attested manifest stays untouched.
  $appManifestFiles = [ordered]@{
    'docker-compose.yml' = (Join-Path $RuntimeDir 'docker-compose.yml')
    'docker-compose.podman.yml' = (Join-Path $RuntimeDir 'docker-compose.podman.yml')
    'container-runtime' = (Join-Path $RuntimeDir 'container-runtime')
    'podman-machine' = (Join-Path $RuntimeDir 'podman-machine')
    'jht-container.service' = (Join-Path $RuntimeDir 'jht-container.service')
    'jht-wrapper.ps1' = $installedWrapper
    'windows-private-acl.ps1' = $installedHelper
    'podman-machine-bridge.ps1' = (Join-Path $BinDir 'podman-machine-bridge.ps1')
    'docker.exe' = (Join-Path $RuntimeShimDir 'docker.exe')
  }
  function Assert-AppManifest {
    param([string]$Path, [string]$Stage)
    $entries = [ordered]@{}
    foreach ($line in [IO.File]::ReadAllLines($Path)) {
      if (-not $line) { continue }
      $pair = $line -split '=', 2
      if ($pair.Count -ne 2 -or -not $pair[1]) { throw "$Stage manifest line is not key=value: $line" }
      if ($entries.Contains($pair[0])) { throw "$Stage manifest repeats $($pair[0])" }
      $entries[$pair[0]] = $pair[1]
    }
    $expected = @('version') + @($appManifestFiles.Keys)
    $missing = @($expected | Where-Object { -not $entries.Contains($_) })
    $extra = @($entries.Keys | Where-Object { $expected -notcontains $_ })
    if ($missing.Count -or $extra.Count) {
      throw "$Stage manifest is not the set the app accepts: missing [$($missing -join ', ')] extra [$($extra -join ', ')]"
    }
    if ($entries['version'] -ne '1') { throw "$Stage manifest version is $($entries['version'])" }
    foreach ($name in $appManifestFiles.Keys) {
      $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $appManifestFiles[$name]).Hash.ToLowerInvariant()
      if ($entries[$name] -ne $actual) { throw "$Stage manifest digest of $name does not match the file" }
    }
    if (([IO.File]::ReadAllText($appManifestFiles['container-runtime'])).Trim() -ne 'podman') {
      throw "$Stage container-runtime does not select podman"
    }
  }
  Assert-AppManifest -Path $manifest -Stage 'after up'

  $writerAst = $wrapperAst.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Write-RuntimeManifest' }, $true)
  if (-not $writerAst) { throw 'installed wrapper Write-RuntimeManifest missing' }
  . ([scriptblock]::Create($writerAst.Extent.Text))
  # the function the writer gives the manifest to the person with: from this elevated process the manifest it writes is the Administrators' until then
  $ownerAst = $wrapperAst.Find({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Set-ProtectedRuntimeNodeOwner' }, $true)
  if (-not $ownerAst) { throw 'installed wrapper Set-ProtectedRuntimeNodeOwner missing' }
  . ([scriptblock]::Create($ownerAst.Extent.Text))
  $ContainerRuntime = 'podman'
  $ComposeFile = $appManifestFiles['docker-compose.yml']
  $WrapperPath = $installedWrapper
  $AclHelperPath = $installedHelper
  $PodmanMachineBridgePath = $appManifestFiles['podman-machine-bridge.ps1']
  $PodmanComposeFile = $appManifestFiles['docker-compose.podman.yml']
  $DockerShim = $appManifestFiles['docker.exe']
  $RuntimeSelectionFile = $appManifestFiles['container-runtime']
  $PodmanMachineFile = $appManifestFiles['podman-machine']
  $ContainerUnitFile = $appManifestFiles['jht-container.service']
  $RuntimeImageFile = Join-Path $RuntimeDir 'runtime-image'
  $RuntimeTierFile = Join-Path $RuntimeDir 'runtime-tier'
  $RuntimeManifest = Join-Path $cleanRoot 'rewritten.runtime-integrity'
  Write-RuntimeManifest
  Assert-AppManifest -Path $RuntimeManifest -Stage 'after upgrade rewrite'
  $rewrittenOwner = ([Security.Principal.NTAccount](Get-Acl -LiteralPath $RuntimeManifest).Owner).Translate([Security.Principal.SecurityIdentifier]).Value
  if ($rewrittenOwner -ne [Security.Principal.WindowsIdentity]::GetCurrent().User.Value) { throw 'the rewritten runtime manifest is not owned by the current user' }
  $RuntimeManifest = $manifest
  Write-Host 'E04 MANIFEST app-accepted-keys PASS'

  # This fixture tests removal of a broad grant, not recovery from an empty
  # child DACL. Removing the parent's inherited ACEs also removes their copies
  # from unprotected children: keep a broad inheritable grant until repair.
  $repairOutside = Join-Path $root 'outside-the-home-installer'
  $repairKept = Join-Path $repairOutside 'kept.txt'
  $acl = Get-Acl $root
  $acl.SetAccessRuleProtection($true, $false)
  $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule($foreign, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')))
  Set-Acl $root $acl

  # Check the persisted precondition, not just the rule object in memory.
  # The old three-argument constructor must fail this regression even when
  # NTFS has not yet removed the old inherited permissions from a child.
  $inheritBoth = [Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [Security.AccessControl.InheritanceFlags]::ObjectInherit
  $fixtureGrants = @((Get-Acl -LiteralPath $root -ErrorAction Stop).Access | Where-Object {
    $_.AccessControlType -eq 'Allow' -and
    $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value -eq $foreign.Value -and
    ($_.InheritanceFlags -band $inheritBoth) -eq $inheritBoth -and
    $_.PropagationFlags -eq [Security.AccessControl.PropagationFlags]::None -and
    ($_.FileSystemRights -band [Security.AccessControl.FileSystemRights]::FullControl) -eq [Security.AccessControl.FileSystemRights]::FullControl
  })
  if ($fixtureGrants.Count -ne 1) { throw 'ACL repair fixture must retain one broad inheritable FullControl grant before repair' }
  $outsideEntries = @(Get-ChildItem -LiteralPath $repairOutside -Force -ErrorAction Stop)
  if (@($outsideEntries | Where-Object { $_.Name -eq 'kept.txt' }).Count -ne 1 -or
      (Get-Content -LiteralPath $repairKept -Raw -ErrorAction Stop).Trim() -ne 'kept') {
    throw 'ACL repair fixture must remain enumerable and preserve kept.txt before repair'
  }
  Write-Host 'ACL_REPAIR_FIXTURE inherited-grant-and-enumeration PASS'

  Invoke-ProtectJhtHomeAclWithDiagnosis -Path $root -BaselineProcesses $beforeCleanStartProcesses
  $effective = Get-Acl $root
  $allowed = @($owner, 'NT AUTHORITY\SYSTEM', 'BUILTIN\Administrators')
  if (-not $effective.AreAccessRulesProtected) { throw 'inheritance still enabled' }
  foreach ($rule in $effective.Access) {
    if ($rule.AccessControlType -eq 'Allow' -and $allowed -notcontains $rule.IdentityReference.Value) {
      throw "unexpected writable ACE: $($rule.IdentityReference.Value)"
    }
  }
  if (-not (Test-PrivateJhtHomeAcl -Path $root)) { throw 'foreign ACE survived repair' }
  foreach ($repaired in @($repairOutside, $repairKept)) {
    if (-not (Test-PrivateJhtHomeAcl -Path $repaired)) { throw "foreign child ACE survived repair: $repaired" }
  }
  if ((Get-Content -LiteralPath $repairKept -Raw -ErrorAction Stop).Trim() -ne 'kept') { throw 'ACL repair changed kept.txt' }
  Write-Host 'ACL_REPAIR_FIXTURE child-privacy-and-content PASS'

  # A broad ACE must fail before docker compose is reached.
  $bad = Join-Path $root 'bad'; New-Item -ItemType Directory $bad | Out-Null
  $badAcl = Get-Acl $bad; $badAcl.SetAccessRuleProtection($true, $false)
  $badAcl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule($foreign, 'FullControl', 'Allow')))
  Set-Acl $bad $badAcl
  $env:JHT_HOME_HOST = $bad
  $env:JHT_RUNTIME_DIR = (Join-Path $root 'runtime')
  $env:JHT_COMPOSE_FILE = (Join-Path $env:JHT_RUNTIME_DIR 'docker-compose.yml')
  $output = @(& { $ErrorActionPreference = 'Continue'; & powershell -NoProfile -File (Join-Path $PSScriptRoot 'jht-wrapper.ps1') up 2>&1 })
  $wrapperExit = $LASTEXITCODE
  $outputText = ($output | Out-String)
  if ($wrapperExit -eq 0 -or -not ($outputText -match 'owner-only|ACL')) { throw 'wrapper did not fail closed before compose' }
  Write-Host 'WINDOWS-CONFIG-ACL-SELFTEST PASS'
} finally { Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue }
exit 0
