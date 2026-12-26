"""Install scripts for openHAB bindings."""

from .installer import BindingInstaller, Question
from .model import ActiveTest, ItemSpec, RuleSpec, ThingSpec, WidgetSpec

__version__ = "1.0.0"
__all__ = ["ActiveTest", "BindingInstaller", "ItemSpec", "Question", "RuleSpec",
           "ThingSpec", "WidgetSpec", "__version__"]
