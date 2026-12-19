# The signing key never leaves the current Windows user account.
param([ValidateSet("init","sign","public")] [string] $Action = "public")
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$root = Join-Path $env:LOCALAPPDATA 'PS5LM-Sweep'
$file = Join-Path $root 'controller-v1.user.dpapi'
$node = Join-Path $env:LOCALAPPDATA 'Qwen Code Desktop\runtime\qwen-code\node\node.exe'
if (!(Test-Path -LiteralPath $node -PathType Leaf)) { throw 'Qwen Code Desktop Node runtime missing' }
$scope = [Security.Cryptography.DataProtectionScope]::CurrentUser
$gen = 'const c=require("crypto"), k=c.generateKeyPairSync("ed25519").privateKey;process.stdout.write(k.export({type:"pkcs8",format:"der"}).toString("base64"))'
$processKey = 'const c=require("crypto"), a=JSON.parse(require("fs").readFileSync(0,"utf8")),k=c.createPrivateKey({type:"pkcs8",format:"der",key:Buffer.from(a.key,"base64")}); const p=c.createPublicKey(k).export({format:"jwk"}); if(p.crv!=="Ed25519")process.exit(1);const b=Buffer.from(a.text,"ascii"); const s=c.sign(null,b,k);if(!c.verify(null,b,c.createPublicKey(k),s))process.exit(2); console.log(a.text?s.toString("hex"):Buffer.from(p.x,"base64url").toString("hex"))'
if ($Action -eq 'init' -and !(Test-Path -LiteralPath $file)) {
    [void][IO.Directory]::CreateDirectory($root)
    $data = & $node -e ($gen.Replace('"','\"'))
    if ($LASTEXITCODE -ne 0 -or !$data) { throw 'Key generation failed' }
    $blob = [Security.Cryptography.ProtectedData]::Protect([Convert]::FromBase64String($data), $null, $scope)
    $f = [IO.File]::Open($file,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $f.Write($blob,0,$blob.Length) } finally { $f.Dispose() }
}
$msg = ''
if ($Action -eq 'sign') {
    $msg = [Console]::In.ReadLine()
    if (!$msg -or $msg.Length -gt 1400 -or $msg -cnotmatch '^S15[|][a-zA-Z0-9._,=|-]+$') { throw 'Invalid request' }
}
$key = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes($file),$null,$scope)
try {
    $packet = @{key=[Convert]::ToBase64String($key);text=$msg} | ConvertTo-Json -Compress
    $answer = $packet | & $node -e ($processKey.Replace('"','\"'))
    if ($LASTEXITCODE -ne 0 -or !$answer) { throw 'Signing failed' }
    if ($Action -eq 'sign' -and $answer -cmatch '^[0-9a-f]{128}$') { Write-Output $answer }
    elseif ($Action -ne 'sign' -and $answer -cmatch '^[0-9a-f]{64}$') { Write-Output $answer }
    else { throw 'Malformed response' }
} finally { [Array]::Clear($key,0,$key.Length) }
