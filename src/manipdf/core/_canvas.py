"""Configure ReportLab once, before any ManiPDF worker creates a canvas."""

from reportlab import rl_config
from reportlab.pdfgen.canvas import Canvas as Canvas

# PDF streams support binary Flate and JPEG directly. ASCII85 adds a Python
# encoding pass and expands compressed image data by roughly a quarter.
rl_config.useA85 = 0
