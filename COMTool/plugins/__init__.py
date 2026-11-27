from . import dbg
from . import protocol
from .import terminal
from . import graph
from . import waterflow
# from . import myplugin

pluginClasses = [dbg.Plugin, protocol.Plugin, terminal.Plugin, graph.Plugin, waterflow.Plugin]
# pluginClasses.append(myplugin.Plugin)

builtinPlugins = {}
for c in pluginClasses:
    builtinPlugins[c.id] = c




