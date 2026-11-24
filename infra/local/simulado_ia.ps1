# "1" si Abastín debe usar el cliente simulado: no está la clave del proveedor elegido (ABASTO_IA_PROVEEDOR, vacía = claude).
# Una clave de Gemini con el proveedor vacío no lo apaga: se usaría Claude, sin clave. Lo llaman los levantar_*.ps1.
$clave = if ("$env:ABASTO_IA_PROVEEDOR".Trim() -eq 'gemini') { $env:GEMINI_API_KEY } else { $env:ANTHROPIC_API_KEY }
if ("$clave".Trim()) { "0" } else { "1" }
