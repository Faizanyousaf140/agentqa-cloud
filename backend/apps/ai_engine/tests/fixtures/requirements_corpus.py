"""A small, synthetic requirements corpus plus questions with known answers.

Used to MEASURE retrieval, not to claim general accuracy: it is tiny and written by us.
Each question names the requirement id that holds the answer (`expected`).
  keyword      the question shares words with the answer
  paraphrase   the question means the same but shares (almost) no words
  unanswerable nothing in the corpus answers it, so retrieval should return nothing
"""

DOCUMENTS = {
    "auth-requirements.md": """# Authentication
REQ-AUTH-1: Users register with an email address and a password of at least 12 characters.

REQ-AUTH-2: After 5 consecutive failed login attempts the account is locked for 15 minutes.

REQ-AUTH-3: A password reset link is emailed to the user and expires after 24 hours.

REQ-AUTH-4: Sessions expire after 30 minutes of inactivity.
""",
    "checkout-requirements.md": """# Checkout and payment
REQ-PAY-1: The system accepts Visa, Mastercard and American Express credit cards.

REQ-PAY-2: A card is charged exactly once per order, even if the customer double-clicks the pay button.

REQ-PAY-3: Declined cards show a clear message and the cart is preserved.

REQ-PAY-4: Orders above 5000 EUR require additional identity verification.
""",
    "cart-and-orders.md": """# Cart and orders
REQ-CART-1: A cart holds at most 99 units of one product.

REQ-CART-2: Customers can cancel an order until it has been shipped.

REQ-CART-3: Refunds are issued to the original payment method within 5 business days.
""",
    "search-and-catalog.md": """# Search
REQ-SRCH-1: Product search returns results in under 2 seconds for catalogues up to 100000 items.

REQ-SRCH-2: Results can be filtered by category, price range and availability.
""",
    "privacy-and-compliance.md": """# Privacy
REQ-PRIV-1: Customers can export all their personal data as a JSON file.

REQ-PRIV-2: Account deletion removes personal data within 30 days.

REQ-PRIV-3: Every administrator action is written to an audit log with user and timestamp.
""",
    "accessibility.md": """# Accessibility
REQ-A11Y-1: All pages meet WCAG 2.1 level AA.

REQ-A11Y-2: Every form field has a visible label and error messages are announced to screen readers.
""",
}

QUESTIONS = [
    # (kind, question, expected requirement id)
    ("keyword", "account locked after failed login attempts", "REQ-AUTH-2"),
    ("keyword", "password reset link expiry", "REQ-AUTH-3"),
    ("keyword", "which credit cards are accepted", "REQ-PAY-1"),
    ("keyword", "charged once if customer double clicks the pay button", "REQ-PAY-2"),
    ("keyword", "maximum units of one product in a cart", "REQ-CART-1"),
    ("keyword", "refund to the original payment method business days", "REQ-CART-3"),
    ("keyword", "export personal data as JSON", "REQ-PRIV-1"),
    ("keyword", "audit log for administrator actions", "REQ-PRIV-3"),
    ("keyword", "filter search results by category price availability", "REQ-SRCH-2"),
    ("keyword", "error messages announced to screen readers", "REQ-A11Y-2"),
    ("keyword", "session expiry after inactivity", "REQ-AUTH-4"),
    ("keyword", "identity verification for large orders", "REQ-PAY-4"),
    ("paraphrase", "how long until an idle user is signed out automatically", "REQ-AUTH-4"),
    ("paraphrase", "can customers get their money back", "REQ-CART-3"),
    ("paraphrase", "what happens when someone enters the wrong password too many times", "REQ-AUTH-2"),
    ("paraphrase", "may a buyer change their mind after purchase", "REQ-CART-2"),
    ("unanswerable", "quantum computing roadmap for satellites", None),
    ("unanswerable", "employee vacation policy and holidays", None),
    ("unanswerable", "how to bake sourdough bread", None),
]
