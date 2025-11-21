# -*- coding: utf-8 -*-

"""
ESC/POS Raw Byte Generator

CRITICAL: This module generates RAW ESC/POS command bytes (NOT templates).
Odoo generates the bytes, PyWebDriver sends them directly to the printer.

Why raw bytes:
- No dependency on template engine
- Precise control over printer behavior
- Hardware handles formatting directly
- Compatible with any ESC/POS printer (3nStar, Epson, etc.)
"""

import logging

try:
    from escpos import printer
    from escpos.constants import BARCODE_TYPES, QR_MODEL_2
    ESCPOS_AVAILABLE = True
except ImportError:
    ESCPOS_AVAILABLE = False
    logging.warning("python-escpos not installed. Install with: pip install python-escpos")

_logger = logging.getLogger(__name__)


class EscposReceiptGenerator:
    """
    Generates raw ESC/POS command bytes for receipt printing.

    All methods return bytes that can be concatenated and base64-encoded
    for transmission to PyWebDriver.

    Usage:
        gen = EscposReceiptGenerator()
        receipt = gen.reset()
        receipt += gen.text('MY STORE', align='center', bold=True)
        receipt += gen.cut()
        receipt_base64 = base64.b64encode(receipt).decode()
    """

    # ESC/POS control codes
    ESC = b'\x1b'
    GS = b'\x1d'
    LF = b'\n'

    # Alignment
    ALIGN_LEFT = ESC + b'\x61\x00'
    ALIGN_CENTER = ESC + b'\x61\x01'
    ALIGN_RIGHT = ESC + b'\x61\x02'

    # Text emphasis
    BOLD_ON = ESC + b'\x45\x01'
    BOLD_OFF = ESC + b'\x45\x00'
    UNDERLINE_ON = ESC + b'\x2d\x01'
    UNDERLINE_OFF = ESC + b'\x2d\x00'
    DOUBLE_HEIGHT_ON = ESC + b'\x21\x10'
    DOUBLE_WIDTH_ON = ESC + b'\x21\x20'
    DOUBLE_SIZE_ON = ESC + b'\x21\x30'
    NORMAL_SIZE = ESC + b'\x21\x00'

    # Printer initialization and paper
    RESET = ESC + b'\x40'
    CUT_FULL = GS + b'\x56\x00'
    CUT_PARTIAL = GS + b'\x56\x01'

    # Code page (UTF-8 support)
    CODEPAGE_UTF8 = ESC + b'\x74\x10'

    def __init__(self, width=48):
        """
        Initialize generator.

        Args:
            width (int): Character width per line (default: 48 for 3nStar)
        """
        self.width = width

    def reset(self):
        """
        Reset printer to default state.

        Returns:
            bytes: Reset command
        """
        return self.RESET + self.CODEPAGE_UTF8

    def text(self, content, align='left', bold=False, underline=False, double_height=False, double_width=False):
        """
        Generate text with formatting.

        Args:
            content (str): Text to print
            align (str): 'left', 'center', or 'right'
            bold (bool): Enable bold
            underline (bool): Enable underline
            double_height (bool): Double height text
            double_width (bool): Double width text

        Returns:
            bytes: Formatted text bytes
        """
        output = b''

        # Set alignment
        if align == 'center':
            output += self.ALIGN_CENTER
        elif align == 'right':
            output += self.ALIGN_RIGHT
        else:
            output += self.ALIGN_LEFT

        # Set emphasis
        if bold:
            output += self.BOLD_ON
        if underline:
            output += self.UNDERLINE_ON

        # Set size
        if double_height and double_width:
            output += self.DOUBLE_SIZE_ON
        elif double_height:
            output += self.DOUBLE_HEIGHT_ON
        elif double_width:
            output += self.DOUBLE_WIDTH_ON
        else:
            output += self.NORMAL_SIZE

        # Add text content (encode as UTF-8)
        try:
            output += content.encode('utf-8')
        except UnicodeEncodeError:
            # Fallback to ASCII if UTF-8 fails
            output += content.encode('ascii', errors='replace')

        # Reset formatting
        if bold:
            output += self.BOLD_OFF
        if underline:
            output += self.UNDERLINE_OFF
        output += self.NORMAL_SIZE

        return output

    def newline(self, count=1):
        """
        Add newlines.

        Args:
            count (int): Number of newlines

        Returns:
            bytes: Newline bytes
        """
        return self.LF * count

    def line(self, char='-', align='left'):
        """
        Print a separator line.

        Args:
            char (str): Character to repeat
            align (str): Alignment

        Returns:
            bytes: Line bytes
        """
        line_text = char * self.width
        return self.text(line_text, align=align) + self.newline()

    def cut(self, partial=False):
        """
        Cut paper.

        Args:
            partial (bool): Partial cut (leaves small tab)

        Returns:
            bytes: Cut command
        """
        return self.newline(3) + (self.CUT_PARTIAL if partial else self.CUT_FULL)

    def barcode(self, data, barcode_type='CODE128', height=50, width=2):
        """
        Generate barcode (if printer supports it).

        Args:
            data (str): Barcode data
            barcode_type (str): Barcode type (default: CODE128)
            height (int): Barcode height in dots
            width (int): Barcode width multiplier (1-6)

        Returns:
            bytes: Barcode command bytes
        """
        # Set barcode height
        output = self.GS + b'\x68' + bytes([height])

        # Set barcode width
        output += self.GS + b'\x77' + bytes([width])

        # CODE128 barcode (type 73)
        barcode_code = 73
        data_bytes = data.encode('ascii', errors='ignore')
        data_len = len(data_bytes)

        output += self.GS + b'\x6b' + bytes([barcode_code, data_len]) + data_bytes

        return output + self.newline(2)

    def qr_code(self, data, size=6):
        """
        Generate QR code (if printer supports it).

        Args:
            data (str): QR code data
            size (int): QR code size (1-16, default: 6)

        Returns:
            bytes: QR code command bytes
        """
        # QR code model
        output = self.GS + b'\x28\x6b\x04\x00\x31\x41\x32\x00'

        # QR code size
        output += self.GS + b'\x28\x6b\x03\x00\x31\x43' + bytes([size])

        # QR code error correction level (default: L)
        output += self.GS + b'\x28\x6b\x03\x00\x31\x45\x30'

        # Store QR code data
        data_bytes = data.encode('utf-8')
        data_len = len(data_bytes) + 3
        output += self.GS + b'\x28\x6b' + bytes([data_len % 256, data_len // 256]) + b'\x31\x50\x30' + data_bytes

        # Print QR code
        output += self.GS + b'\x28\x6b\x03\x00\x31\x51\x30'

        return output + self.newline(2)

    def cash_drawer(self):
        """
        Trigger cash drawer (if connected).

        Returns:
            bytes: Cash drawer command
        """
        # Standard cash drawer pulse (pin 2)
        return ESC + b'\x70\x00\x32\xfa'


def generate_receipt_from_order(order):
    """
    Generate receipt bytes from a POS order.

    Args:
        order (recordset): pos.order record

    Returns:
        bytes: Raw ESC/POS bytes ready for base64 encoding
    """
    gen = EscposReceiptGenerator()
    receipt = gen.reset()

    # Header
    company = order.company_id
    receipt += gen.text(company.name, align='center', bold=True, double_height=True)
    receipt += gen.newline()

    if company.street:
        receipt += gen.text(company.street, align='center')
        receipt += gen.newline()

    if company.phone:
        receipt += gen.text(f'Tel: {company.phone}', align='center')
        receipt += gen.newline()

    receipt += gen.newline()
    receipt += gen.line('=')

    # Order info
    receipt += gen.text(f'Receipt: {order.name}', bold=True)
    receipt += gen.newline()
    receipt += gen.text(f'Date: {order.date_order.strftime("%Y-%m-%d %H:%M")}')
    receipt += gen.newline()

    if order.partner_id and order.partner_id.name != 'Anonymous Customer':
        receipt += gen.text(f'Customer: {order.partner_id.name}')
        receipt += gen.newline()

    receipt += gen.line('-')

    # Line items
    for line in order.lines:
        # Product name
        receipt += gen.text(line.product_id.name)
        receipt += gen.newline()

        # Quantity x Price = Total
        qty_str = f'{line.qty:.2f}'
        price_str = f'{line.price_unit:.2f}'
        total_str = f'{line.price_subtotal_incl:.2f}'

        detail_line = f'  {qty_str} x {price_str} = {total_str}'
        receipt += gen.text(detail_line)
        receipt += gen.newline()

    receipt += gen.line('-')

    # Totals
    subtotal_line = f'Subtotal:'.ljust(30) + f'{order.amount_total - order.amount_tax:.2f}'.rjust(18)
    receipt += gen.text(subtotal_line)
    receipt += gen.newline()

    if order.amount_tax > 0:
        tax_line = f'Tax:'.ljust(30) + f'{order.amount_tax:.2f}'.rjust(18)
        receipt += gen.text(tax_line)
        receipt += gen.newline()

    receipt += gen.line('=')

    total_line = f'TOTAL:'.ljust(30) + f'{order.amount_total:.2f}'.rjust(18)
    receipt += gen.text(total_line, bold=True, double_height=True)
    receipt += gen.newline(2)

    # Payment info
    for payment in order.payment_ids:
        payment_line = f'{payment.payment_method_id.name}:'.ljust(30) + f'{payment.amount:.2f}'.rjust(18)
        receipt += gen.text(payment_line)
        receipt += gen.newline()

    receipt += gen.newline()
    receipt += gen.line('-')

    # Footer
    receipt += gen.text('Thank you for your purchase!', align='center')
    receipt += gen.newline()

    # Optional: QR code with order reference
    # receipt += gen.qr_code(order.name)

    # Cut
    receipt += gen.cut()

    return receipt
