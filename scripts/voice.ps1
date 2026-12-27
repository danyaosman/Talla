$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$dir = New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot "../.feasibility")
$lines = @(
 "Use your check connection tool now. Remember the word tulip. Describe the shape and color on the screen in three sentences.",
 "Stop. Say only hello.",
 "What word did I ask you to remember?",
 "What color and shape are visible now?",
 "Please repeat the remembered word.",
 "Please recommend a men's dinner outfit with shoes under five hundred dirhams."
)
try {
  for ($i=0; $i -lt $lines.Length; $i++) {
    $voice.SetOutputToWaveFile((Join-Path $dir.FullName "voice$i.wav"), $format)
    $voice.Speak($lines[$i])
    $voice.SetOutputToNull()
  }
} finally { $voice.Dispose() }
