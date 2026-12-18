# Cria na área de trabalho os atalhos do Limitador de Tempo (rode pelo "Criar atalhos.bat").
# Pode rodar de novo quando quiser: os atalhos que já existem são recriados.
$ErrorActionPreference = 'Stop'

$pasta = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$lancador = Join-Path $pasta 'iniciar.pyw'

# Mesma busca dos arquivos .bat: o Python 3.11 do usuario e, se nao houver, o que estiver no PATH.
$pythonw = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\pythonw.exe'
if (-not (Test-Path $pythonw)) {
    $comando = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if ($comando) { $pythonw = $comando.Source }
}
if (-not (Test-Path $pythonw)) {
    Write-Host 'Não encontrei o Python (pythonw.exe). Instale o Python 3.11 e rode de novo.'
    exit 1
}
if (-not (Test-Path $lancador)) {
    Write-Host "Não encontrei o iniciar.pyw em $pasta. Rode este arquivo de dentro da pasta do programa."
    exit 1
}

$area = [Environment]::GetFolderPath('Desktop')
$atalhos = @(
    @{ Nome = 'Cronômetro';         Argumentos = '--mostrar cronometro'; Icone = 'cronometro.ico'; Texto = 'Abre a janelinha do cronômetro e do banco de horas' }
)

$shell = New-Object -ComObject WScript.Shell
foreach ($item in $atalhos) {
    $destino = Join-Path $area ($item.Nome + '.lnk')
    if (Test-Path $destino) { Remove-Item $destino -Force }
    $atalho = $shell.CreateShortcut($destino)
    $atalho.TargetPath = $pythonw
    $atalho.Arguments = '"' + $lancador + '" ' + $item.Argumentos
    $atalho.WorkingDirectory = $pasta
    $atalho.IconLocation = (Join-Path $pasta ('icones\' + $item.Icone)) + ',0'
    $atalho.Description = $item.Texto
    $atalho.Save()
    Write-Host ('Atalho criado: ' + $item.Nome)
}
Write-Host ''
Write-Host 'Pronto. O atalho Cronômetro está na sua área de trabalho. O painel completo abre pelo botão da janelinha.'
