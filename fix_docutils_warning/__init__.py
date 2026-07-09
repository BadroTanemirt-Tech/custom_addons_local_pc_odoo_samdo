# -*- coding: utf-8 -*-
"""
Fix Docutils Deprecation Warning

This module fixes the deprecation warning in ir_module.py by replacing
the deprecated traverse() method with findall() in MyFilterMessages class.

This is a monkey patch that will persist even after Odoo updates.
"""

import logging
from odoo.addons.base.models import ir_module
from docutils import nodes

_logger = logging.getLogger(__name__)

# Store the original method in case we need it
_original_apply = ir_module.MyFilterMessages.apply

def _patched_apply(self):
    """
    Patched version of MyFilterMessages.apply() that uses findall()
    instead of the deprecated traverse() method.
    
    This method searches for system messages in docutils documents
    and removes them after logging a warning.
    """
    for node in self.document.findall(nodes.system_message):
        _logger.warning("docutils' system message present: %s", str(node))
        node.parent.remove(node)

# Apply the monkey patch
ir_module.MyFilterMessages.apply = _patched_apply

_logger.info("Applied monkey patch to MyFilterMessages.apply() - using findall() instead of deprecated traverse()")

