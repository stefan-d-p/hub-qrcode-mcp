from fastmcp import FastMCP
from starlette.responses import JSONResponse
from auth import verifier
import qrcode
from io import BytesIO
import base64
from pydantic import Field

mcp = FastMCP(
    name="QrCode MCP Server",
    version="1.0.0",
    auth=verifier
)

def qr_to_data_uri(
    data: str,
    box_size: int = 10,
    error_correction=qrcode.constants.ERROR_CORRECT_L
) -> str:
    """
    Helper function that converts any data into a QR code PNG data URI.
    
    This function handles the core QR code generation logic:
    1. Creates a QR code object with specified error correction and size
    2. Adds the data and optimizes the QR code version (complexity)
    3. Generates a PIL Image object
    4. Saves it to an in-memory buffer as PNG
    5. Encodes as base64 and wraps in data URI format
    
    Args:
        data: The string data to encode in the QR code
        box_size: Size of each QR code module in pixels (default: 10)
                  Larger values create bigger, easier-to-scan codes
                  Typical range: 5-20 pixels
        error_correction: QR code error correction level (default: L for ~7% recovery)
    
    Returns:
        A data URI string that can be directly used in HTML or returned to clients
    """

    # Create QR code instance with configuration
    qr = qrcode.QRCode(
        version=1,
        error_correction=error_correction,
        box_size=box_size,
        border=4
    )

    # Add data and generate the QR code matrix
    qr.add_data(data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)

    img_base64 = base64.b64encode(buffer.read()).decode()
    return f"data:image/png;base64,{img_base64}"

@mcp.tool()
def create_url_qrcode(
    url: str = Field(description="The complete URL including protocol (e.g., https://example.com)"),
    size: int = Field(default=10, description="Size of each QR code module in pixels. Use larger values (15-20) for printing or distant scanning, smaller values (5-8) for digital displays")
) -> str:
    """
    Generate a QR code for a URL.
    
    When scanned, this QR code will direct users to the specified website.
    Perfect for sharing links, promotional materials, or business cards.
    
    Args:
        url: The complete URL including protocol (e.g., https://example.com)
        size: Size of each QR code module in pixels (default: 10)
              Use larger values (15-20) for printing or distant scanning
              Use smaller values (5-8) for digital displays or close scanning
    
    Returns:
        PNG data URI of the generated QR code
    """
    return qr_to_data_uri(url, box_size=size)

@mcp.tool()
def create_vcard_qrcode(
    name: str = Field(description="Full name (required)"),
    phone: str = Field(default="", description="Phone number in any format"),
    email: str = Field(default="", description="Email address"),
    organization: str = Field(default="", description="Company or organization name"),
    title: str = Field(default="", description="Job title or position"),
    url: str = Field(default="", description="Website URL"),
    address: str = Field(default="", description="Physical address"),
    size: int = Field(default=10, description="Size of each QR code module in pixels. vCards with lots of information may need larger sizes for reliable scanning")
) -> str:
    """
    Generate a QR code containing vCard contact information.
    
    When scanned, this will allow users to quickly save contact information
    to their phone's address book. The vCard format (version 3.0) is
    universally supported by smartphones.
    
    Args:
        name: Full name (required)
        phone: Phone number in any format
        email: Email address
        organization: Company or organization name
        title: Job title or position
        url: Website URL
        address: Physical address
        size: Size of each QR code module in pixels (default: 10)
              vCards with lots of information may need larger sizes for reliable scanning
    
    Returns:
        PNG data URI of the generated QR code
    """
    # Build vCard 3.0 format string
    # Each field is on its own line, empty fields are omitted
    vcard = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{name}"]
    
    if phone:
        vcard.append(f"TEL:{phone}")
    if email:
        vcard.append(f"EMAIL:{email}")
    if organization:
        vcard.append(f"ORG:{organization}")
    if title:
        vcard.append(f"TITLE:{title}")
    if url:
        vcard.append(f"URL:{url}")
    if address:
        vcard.append(f"ADR:{address}")
    
    vcard.append("END:VCARD")
    
    # Join with line breaks as required by vCard spec
    vcard_str = "\n".join(vcard)
    return qr_to_data_uri(vcard_str, box_size=size)

@mcp.tool()
def create_email_qrcode(
    email: str = Field(description="Recipient email address (required)"),
    subject: str = Field(default="", description="Email subject line"),
    body: str = Field(default="", description="Email body text"),
    size: int = Field(default=10, description="Size of each QR code module in pixels. Longer subjects or bodies will require larger sizes")
) -> str:
    """
    Generate a QR code that opens an email client with pre-filled information.
    
    When scanned, this will open the user's default email app with the
    recipient, subject, and body pre-populated. Uses the mailto: URI scheme.
    
    Args:
        email: Recipient email address (required)
        subject: Email subject line
        body: Email body text
        size: Size of each QR code module in pixels (default: 10)
              Longer subjects or bodies will require larger sizes
    
    Returns:
        PNG data URI of the generated QR code
    """
    # Build mailto URI according to RFC 6068
    mailto = f"mailto:{email}"
    
    # Add optional parameters with proper URL encoding
    params = []
    if subject:
        params.append(f"subject={subject}")
    if body:
        params.append(f"body={body}")
    
    if params:
        mailto += "?" + "&".join(params)
    
    return qr_to_data_uri(mailto, box_size=size)


@mcp.tool()
def create_sms_qrcode(
    phone: str = Field(description="Phone number to send SMS to (required)"),
    message: str = Field(default="", description="Pre-filled message text"),
    size: int = Field(default=10, description="Size of each QR code module in pixels. Longer messages benefit from larger sizes for better scanning")
) -> str:
    """
    Generate a QR code that opens SMS/messaging app with pre-filled information.
    
    When scanned, this will open the user's messaging app with the phone
    number and optional message pre-populated. Uses the sms: URI scheme.
    
    Args:
        phone: Phone number to send SMS to (required)
        message: Pre-filled message text
        size: Size of each QR code module in pixels (default: 10)
              Longer messages benefit from larger sizes for better scanning
    
    Returns:
        PNG data URI of the generated QR code
    """
    # Build SMS URI - format varies slightly by platform but this works universally
    sms_uri = f"sms:{phone}"
    
    if message:
        # Use ? for iOS compatibility, : for Android - most scanners handle both
        sms_uri += f"?body={message}"
    
    return qr_to_data_uri(sms_uri, box_size=size)


@mcp.tool()
def create_wifi_qrcode(
    ssid: str = Field(description="Network name (SSID) - required"),
    password: str = Field(description="Network password - required"),
    security: str = Field(default="WPA", description="Security type: 'WPA', 'WEP', or 'nopass'"),
    hidden: bool = Field(default=False, description="Whether the network SSID is hidden"),
    size: int = Field(default=10, description="Size of each QR code module in pixels. Long passwords or SSIDs may require larger sizes")
) -> str:
    """
    Generate a QR code for WiFi network credentials.
    
    When scanned, this will allow users to automatically connect to a WiFi
    network without manually entering the password. This uses the WIFI:
    format that's widely supported by modern smartphones.
    
    Args:
        ssid: Network name (SSID) - required
        password: Network password - required
        security: Security type - "WPA", "WEP", or "nopass" (default: WPA)
        hidden: Whether the network SSID is hidden (default: False)
        size: Size of each QR code module in pixels (default: 10)
              Long passwords or SSIDs may require larger sizes
    
    Returns:
        PNG data URI of the generated QR code
    """
    # Build WiFi connection string according to ZXing specification
    # Format: WIFI:T:WPA;S:mynetwork;P:mypassword;H:false;;
    # The double semicolon at the end is required
    
    # Escape special characters in SSID and password (semicolons, colons, backslashes)
    def escape_wifi_string(s: str) -> str:
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(":", "\\:")
    
    ssid_escaped = escape_wifi_string(ssid)
    password_escaped = escape_wifi_string(password)
    hidden_str = "true" if hidden else "false"
    
    wifi_str = f"WIFI:T:{security};S:{ssid_escaped};P:{password_escaped};H:{hidden_str};;"
    
    return qr_to_data_uri(wifi_str, box_size=size)    

@mcp.custom_route("/health", methods=["GET"])
def health_check(request):
    return JSONResponse({ "status": "healthy", "service": "qrcode-mcp-server" })

app = mcp.http_app(transport="streamable-http", stateless_http="true")

if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=8000
    )