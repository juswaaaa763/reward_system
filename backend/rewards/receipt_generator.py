from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen import canvas
from io import BytesIO
from datetime import datetime
import qrcode
from django.conf import settings


class RedemptionReceiptGenerator:
    """
    Generate PDF receipt for item redemptions
    """

    def __init__(self, redemption):
        self.redemption = redemption
        self.buffer = BytesIO()
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#0D6EFD'),
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )

        self.heading_style = ParagraphStyle(
            'CustomHeading',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#333333'),
            spaceAfter=12,
            fontName='Helvetica-Bold'
        )

        self.normal_style = ParagraphStyle(
            'CustomNormal',
            parent=self.styles['Normal'],
            fontSize=11,
            textColor=colors.HexColor('#666666'),
            spaceAfter=6
        )

        self.footer_style = ParagraphStyle(
            'CustomFooter',
            parent=self.styles['Normal'],
            fontSize=9,
            textColor=colors.gray,
            alignment=TA_CENTER
        )

    def _generate_qr_code(self):
        """Generate QR code for redemption verification"""
        qr = qrcode.QRCode(version=1, box_size=10, border=2)
        qr_data = f"REDEMPTION:{self.redemption.redemption_uuid}"
        qr.add_data(qr_data)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        qr_buffer = BytesIO()
        img.save(qr_buffer, format='PNG')
        qr_buffer.seek(0)

        return qr_buffer

    def generate(self):
        """
        Generate the PDF receipt

        Returns:
            BytesIO: PDF file buffer
        """
        doc = SimpleDocTemplate(
            self.buffer,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18,
        )

        # Container for PDF elements
        elements = []

        # Header
        elements.append(Paragraph("COMMUNITY REWARD SYSTEM", self.title_style))
        elements.append(Paragraph("Item Redemption Receipt", self.heading_style))
        elements.append(Spacer(1, 0.3 * inch))

        # Receipt Number and Date
        receipt_info_data = [
            ['Receipt #:', str(self.redemption.redemption_uuid)[:8].upper()],
            ['Date Issued:', datetime.now().strftime('%B %d, %Y %I:%M %p')],
            ['Status:', self.redemption.get_status_display()]
        ]

        receipt_info_table = Table(receipt_info_data, colWidths=[2*inch, 4*inch])
        receipt_info_table.setStyle(TableStyle([
            ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
            ('FONT', (1, 0), (1, -1), 'Helvetica', 10),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))

        elements.append(receipt_info_table)
        elements.append(Spacer(1, 0.3 * inch))

        # Citizen Information
        elements.append(Paragraph("CITIZEN INFORMATION", self.heading_style))

        citizen_data = [
            ['Name:', f"{self.redemption.citizen.first_name} {self.redemption.citizen.last_name}"],
            ['Email:', self.redemption.citizen.email],
            ['Phone:', self.redemption.citizen.phone_number or 'N/A'],
        ]

        citizen_table = Table(citizen_data, colWidths=[2*inch, 4*inch])
        citizen_table.setStyle(TableStyle([
            ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
            ('FONT', (1, 0), (1, -1), 'Helvetica', 10),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#333333')),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))

        elements.append(citizen_table)
        elements.append(Spacer(1, 0.3 * inch))

        # Item Details
        elements.append(Paragraph("REDEEMED ITEM", self.heading_style))

        item_data = [
            ['Item', 'Quantity', 'Points Each', 'Total Points'],
            [
                self.redemption.item.name,
                str(self.redemption.quantity),
                str(self.redemption.item.points_cost),
                str(self.redemption.total_points)
            ]
        ]

        item_table = Table(item_data, colWidths=[3*inch, 1*inch, 1.2*inch, 1.2*inch])
        item_table.setStyle(TableStyle([
            # Header row
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0D6EFD')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 11),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            # Data row
            ('FONT', (0, 1), (-1, -1), 'Helvetica', 10),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#333333')),
            ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
            # All cells
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#DDDDDD')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ]))

        elements.append(item_table)
        elements.append(Spacer(1, 0.2 * inch))

        # Item Description
        if self.redemption.item.description:
            elements.append(Paragraph(f"<b>Description:</b> {self.redemption.item.description}", self.normal_style))
            elements.append(Spacer(1, 0.2 * inch))

        # Processing Information (if approved)
        if self.redemption.status == 'APPROVED':
            elements.append(Paragraph("✓ APPROVAL INFORMATION", self.heading_style))

            approval_data = [
                ['Approved By:', self.redemption.processed_by.get_full_name() if self.redemption.processed_by else 'N/A'],
                ['Approval Date:', self.redemption.processed_at.strftime('%B %d, %Y %I:%M %p') if self.redemption.processed_at else 'N/A'],
                ['Authority:', 'Municipal Hall - Community Rewards Office'],
            ]

            if self.redemption.processing_notes:
                approval_data.append(['Notes:', self.redemption.processing_notes])

            approval_table = Table(approval_data, colWidths=[2*inch, 4*inch])
            approval_table.setStyle(TableStyle([
                ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
                ('FONT', (1, 0), (1, -1), 'Helvetica', 10),
                ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#0D6EFD')),
                ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#E8F0FF')),
                ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
                ('RIGHTPADDING', (0, 0), (-1, -1), 8),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#0D6EFD')),
                ('LINEWIDTH', (0, 0), (-1, -1), 2),
            ]))

            elements.append(approval_table)
            elements.append(Spacer(1, 0.3 * inch))

        # QR Code for verification - Centered and prominent
        elements.append(Spacer(1, 0.2 * inch))
        elements.append(Paragraph("VERIFICATION QR CODE", self.heading_style))
        elements.append(Paragraph("Scan this QR code at the Municipal Hall to verify and claim your item", self.normal_style))
        elements.append(Spacer(1, 0.15 * inch))

        qr_buffer = self._generate_qr_code()
        qr_image = Image(qr_buffer, width=2.5*inch, height=2.5*inch)
        
        # Create a centered table for the QR code
        qr_table = Table([[qr_image]], colWidths=[6*inch])
        qr_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8F9FA')),
            ('GRID', (0, 0), (-1, -1), 2, colors.HexColor('#0D6EFD')),
            ('PADDING', (0, 0), (-1, -1), 12),
        ]))
        
        elements.append(qr_table)
        elements.append(Spacer(1, 0.3 * inch))

        # Important Instructions
        elements.append(Paragraph("IMPORTANT INSTRUCTIONS", self.heading_style))

        instructions = [
            "1. Present this receipt along with a valid ID at the Municipal Hall",
            "2. Items must be claimed within 30 days from approval date",
            "3. This receipt is non-transferable",
            "4. Items are subject to availability",
            "5. For inquiries, contact the Municipal Hall",
        ]

        for instruction in instructions:
            elements.append(Paragraph(instruction, self.normal_style))

        elements.append(Spacer(1, 0.4 * inch))

        # Terms & Conditions (if any)
        if self.redemption.item.terms_conditions:
            elements.append(Paragraph("TERMS & CONDITIONS", self.heading_style))
            elements.append(Paragraph(self.redemption.item.terms_conditions, self.normal_style))
            elements.append(Spacer(1, 0.3 * inch))

        # Footer
        elements.append(Spacer(1, 0.5 * inch))
        elements.append(Paragraph(
            "Thank you for your participation in community events!",
            self.footer_style
        ))
        elements.append(Paragraph(
            f"Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}",
            self.footer_style
        ))
        elements.append(Paragraph(
            "This is a computer-generated receipt and does not require a signature.",
            self.footer_style
        ))

        # Build PDF
        doc.build(elements)

        # Get PDF from buffer
        self.buffer.seek(0)
        return self.buffer

    def get_filename(self):
        """Get suggested filename for the receipt"""
        return f"receipt_{self.redemption.redemption_uuid}_{datetime.now().strftime('%Y%m%d')}.pdf"


def generate_redemption_receipt(redemption):
    """
    Helper function to generate receipt for a redemption

    Args:
        redemption: Redemption object

    Returns:
        tuple: (BytesIO buffer, filename)
    """
    generator = RedemptionReceiptGenerator(redemption)
    pdf_buffer = generator.generate()
    filename = generator.get_filename()

    return pdf_buffer, filename
