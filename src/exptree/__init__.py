"""ExpTree: hypothesis logic tree, minimal-order experiments, DoE, BO, lean validation."""
from .tree import Cost, Node, Resolved, Tree, entropy
from . import priority, yamlite

__all__ = ["Tree", "Node", "Cost", "Resolved", "entropy", "priority", "yamlite"]
__version__ = "0.0.2"
