"""
Custom renderers for the rewards app
"""
from rest_framework.renderers import BaseRenderer


class PDFRenderer(BaseRenderer):
    """
    Custom renderer for PDF responses
    Allows DRF to handle PDF content with proper content negotiation
    """
    media_type = 'application/pdf'
    format = 'pdf'
    charset = None

    def render(self, data, accepted_media_type=None, renderer_context=None):
        """Render PDF data directly without modification"""
        # data should be bytes from the PDF generation
        if isinstance(data, bytes):
            return data
        # If it's a dict with 'content', extract bytes
        if isinstance(data, dict) and 'content' in data:
            return data['content']
        return b''
