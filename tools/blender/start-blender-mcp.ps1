# Opens Blender with the MCP server already running. Leave the window open while an agent uses it.
# Set BLENDER_EXE to your blender executable, or have 'blender' on PATH.
$blender = if ($env:BLENDER_EXE) { $env:BLENDER_EXE } else { 'blender' }
& $blender --python (Join-Path $PSScriptRoot 'blender_mcp_start.py')
