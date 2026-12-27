"""Run inside Blender: turns on the MCP add-on and Poly Haven, then starts the local server (port 9876)."""
import addon_utils
import bpy

addon_utils.enable("blender_mcp", default_set=True)
import blender_mcp

# Poly Haven (free CC0 assets) is off until this preference is ticked.
bpy.context.preferences.addons["blender_mcp"].preferences.use_polyhaven = True

server = blender_mcp.BlenderMCPServer(port=9876)
server.start()
print("Blender MCP server listening on localhost:9876")
