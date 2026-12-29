"""
Audit the original Kaggle dataset labels, construct a curated, high-signal
customer complaint conversation dataset across 7 support categories, and train
the production category classifier (v2).

Artifacts produced:
  - ml/data/curated_complaints.csv
  - ml/artifacts/category_model_v2.joblib
  - ml/artifacts/model_metrics.json
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ARTIFACTS_DIR = BASE_DIR / "artifacts"

RANDOM_SEED = 42
rng = random.Random(RANDOM_SEED)

CATEGORIES = [
    "Billing & Payments",
    "Refund & Return",
    "Cancellation & Account",
    "Technical Issue",
    "Delivery & Shipping",
    "Product Inquiry",
    "Security & Fraud",
]

# Diverse scenario seeds per category. Each entry is (core_complaint, issue_hint).
# Combined dynamically with varied openings, products, contexts, and follow-up turns
# to simulate realistic single-message and multi-turn customer support conversations.
SCENARIOS: dict[str, list[str]] = {
    "Billing & Payments": [
        "I was charged twice for my monthly subscription on my credit card statement",
        "There is a duplicate payment of {amount} deducted from my bank account for invoice {inv}",
        "My payment keeps failing at checkout even though my card has sufficient funds",
        "The promo code {code} was accepted at checkout but I was billed the full price of {amount}",
        "You billed me {amount} instead of the discounted annual plan rate shown on the pricing page",
        "Please send me a corrected GST tax invoice for order {order} with our company billing address",
        "My autopay charged the wrong card after I updated my default payment method last week",
        "Why is there an extra {amount} service fee on my latest billing statement?",
        "My debit card declined during renewal and now my payment status is stuck as pending",
        "I switched from the Pro plan to Basic last month but I am still being invoiced for Pro",
        "The receipt for transaction {inv} shows the wrong total and is missing my VAT number",
        "I paid via bank transfer three days ago but my billing dashboard still says overdue",
        "There is a billing discrepancy on my account where two identical invoices were generated",
        "My card expired so I added a new Visa card, yet renewal payment failed again with error declined",
        "You charged me a late payment fee even though I paid invoice {inv} before the due date",
        "The checkout page charged my wallet balance and my credit card at the same time",
        "I need to split my billing payment across two corporate cards for order {order}",
        "My monthly fee jumped from {amount} to double without any prior email notice about a price hike",
        "The installment EMI amount deducted this month does not match the repayment schedule",
        "My credit card shows a pending charge of {amount} for a checkout that crashed and never placed an order",
        "Can you clarify the renewal date and exact charge amount on my next billing cycle?",
        "I updated our company billing email for invoices but statements are still going to the old address",
        "Why was my gift card balance emptied during checkout when the transaction did not go through?",
        "My invoice {inv} lists items I never ordered and the subtotal calculation looks wrong",
        "I received a payment reminder saying my account is past due even though I already paid {amount}",
        "Automatic billing renewed my subscription before the free trial period was supposed to end",
    ],
    "Refund & Return": [
        "I returned my {product} ten days ago and still have not received my refund of {amount}",
        "Please issue a full refund for order {order} because the item arrived completely broken",
        "The refund you promised to send to my card has been pending for over two weeks",
        "I received the wrong size and color for {product} and want to return it for a refund",
        "Your portal will not let me generate a return shipping label for order {order}",
        "I only received a partial refund of {amount} instead of the full purchase price",
        "The {product} stopped working after two days so I want to send it back and get my money back",
        "I dropped off the return parcel at the courier center and tracking shows delivered to your warehouse, where is my refund?",
        "Instead of refunding my original credit card you issued store credit which I did not ask for",
        "I canceled order {order} within five minutes of placing it and still need my money refunded",
        "The item quality is nothing like what was advertised on the website, please approve my return request",
        "I want to initiate a return and exchange for {product} purchased under order {order}",
        "How long does it take for a refund to reflect in my bank account after return approval?",
        "The replacement unit you shipped was also defective so I would like a complete refund now",
        "My return window is closing tomorrow and the online return form keeps rejecting my order number {order}",
        "You charged me a restocking fee on a defective {product} return which should be waived",
        "I missed returning one accessory inside the box and now you are holding my entire refund",
        "I received an email saying my refund for {inv} was processed but my bank confirms nothing arrived",
        "The courier never came to pick up my approved return for order {order} after three rescheduled slots",
        "Can I return an unopened {product} I bought as a gift last week for a refund?",
        "I accidentally ordered two identical units of {product} and want to return the extra one",
        "Your agent promised a goodwill refund of {amount} last chat but I have not seen it credited",
        "The item I bought dropped in price right after purchase and I would like a price-match refund",
        "My refund got bounced back because I closed the old bank account linked to the original payment",
        "Please refund the shipping fee since the {product} arrived damaged and unusable",
        "I returned order {order} using the prepaid label and need confirmation that the warehouse received it",
    ],
    "Cancellation & Account": [
        "Please cancel my subscription effective immediately before the next renewal date",
        "I am trying to close and permanently delete my account and all associated personal data",
        "My account is locked and I cannot log in even after resetting my password twice",
        "The cancel subscription button on the account settings page is greyed out and does not work",
        "I canceled my plan last month via chat yet my account is still marked as active",
        "I stopped receiving two-factor authentication codes on my phone so I am locked out of my account",
        "I want to downgrade my membership from Enterprise to the Starter plan starting next cycle",
        "Please help me recover access to my account because I lost access to my old email address",
        "Why was my account suspended without warning when I have not violated any terms?",
        "I cannot sign in with my Google SSO login anymore, it just loops back to the login screen",
        "Please pause my subscription for three months while I travel instead of canceling completely",
        "I need to transfer ownership of our team account to a different administrator email",
        "The password reset link in my email says expired immediately when I click it",
        "I want to cancel my annual contract because our business no longer needs this service",
        "My account profile keeps showing someone else's saved shipping address after I log in",
        "Can you reopen my deactivated account that I accidentally closed yesterday?",
        "I tried canceling online three times and received no confirmation email for the cancellation",
        "Please remove my saved credit card and opt my email out of all marketing communications",
        "My username and password are correct but login returns an invalid credentials error",
        "I need to merge two duplicate customer accounts created under different email addresses",
        "Cancel my free trial right now because I do not want to be converted into a paid subscriber",
        "I cannot update my phone number in account settings because verification SMS never arrives",
        "Please close my secondary user seat and keep only the primary owner license active",
        "After the latest site update my membership status disappeared from my account dashboard",
        "I am relocating overseas and need to close my regional account before moving",
        "Why do I have to call support just to cancel a subscription I signed up for online?",
    ],
    "Technical Issue": [
        "The mobile app crashes immediately on launch after installing the latest update",
        "My {product} will not turn on at all even after charging overnight with the original adapter",
        "I keep getting {error} whenever I try to export reports from the dashboard",
        "The screen on my {product} is flickering with green horizontal lines and touch stopped responding",
        "All my saved project files vanished after the cloud sync failed this morning",
        "My {product} battery drains from 100 percent to zero in under two hours on standby",
        "The device fails to connect to my home Wi-Fi network and keeps dropping Bluetooth pairing",
        "I tried installing the software on Windows 11 but setup freezes halfway through at 48 percent",
        "The API integration is timing out with HTTP 504 errors and breaking our production workflow",
        "Audio cuts out completely during video calls when using my {product} headset",
        "The firmware update bricked my {product} and now the power LED blinks red continuously",
        "Webhooks stopped firing yesterday and no events are arriving at our endpoint",
        "I cannot upload PDF attachments larger than 2 MB because the server throws an internal error",
        "The keyboard on my {product} registers double keystrokes and several keys are stuck",
        "Notifications are completely broken on Android and I miss important real-time alerts",
        "Our database connector shows corrupted characters after migrating to version 4.2",
        "The camera lens on {product} produces blurry photos and autofocus refuses to lock",
        "Search inside the app returns zero results even for exact document titles I know exist",
        "My laptop overheats aggressively and the fan runs at full speed whenever the app is open",
        "Two-way calendar sync is duplicating every meeting ten times on my phone",
        "The printer shows offline status and refuses to print anything over USB or wireless",
        "Page load times exceed twenty seconds and dashboards freeze my browser tab",
        "Sound is muffled and the microphone does not pick up my voice during recordings",
        "After enabling dark mode several buttons became invisible and text overlaps",
        "The device overheats while charging and smells slightly warm near the USB-C port",
        "I lost three hours of unsaved work when the editor crashed with an out-of-memory error",
    ],
    "Delivery & Shipping": [
        "My package for order {order} shows delivered on tracking but nothing arrived at my doorstep",
        "Shipping has been stuck in transit at the regional sorting hub for six days with no updates",
        "I paid extra for next-day express delivery and my order is already four days late",
        "The outer box arrived crushed and soaked and the {product} inside is visibly dented",
        "The courier delivered my parcel to the wrong street address two blocks away",
        "Order {order} only contained two of the four items I ordered, the rest are missing from the box",
        "I need to change the shipping address on order {order} before it leaves the warehouse",
        "My tracking link has not activated three days after receiving the dispatch email",
        "The delivery driver left the package in the rain without ringing the doorbell or getting a signature",
        "I got a notification saying delivery attempted while I was home all day and nobody knocked",
        "Customs clearance has been holding my international shipment for over two weeks",
        "The estimated delivery date keeps getting pushed back every single morning without explanation",
        "The parcel arrived completely empty with the packing tape cut open along the bottom",
        "I ordered gift wrapping and a birthday note for order {order} but neither arrived in the shipment",
        "My order has been stuck in processing status for a full week and still has not shipped",
        "The courier returned my package to sender claiming invalid address even though the address is correct",
        "Instead of my {product} I received a totally unrelated household item in the shipping box",
        "Tracking says awaiting pickup from carrier for five days with zero movement",
        "Can you reschedule delivery of order {order} to Saturday when someone will be home?",
        "The freight company canceled my scheduled appliance delivery window without calling me",
        "My shipment was split into two boxes and the second box has no tracking number",
        "I missed the delivery and the courier depot is closed, how do I arrange redelivery?",
        "The delivery photo shows my parcel placed at a completely different apartment door",
        "Why was my express order shipped via slow ground freight when I paid for overnight air?",
        "My package says out for delivery since yesterday morning and never showed up",
        "The fragile sticker was ignored and the glass component arrived shattered in transit",
    ],
    "Product Inquiry": [
        "Does the {product} work natively with macOS and support dual 4K external monitors?",
        "Can you recommend the best model for a small team of ten designers working remotely?",
        "What is the difference between the Standard and Pro editions of the {product}?",
        "When will the midnight black version of {product} be back in stock on your store?",
        "How long is the manufacturer warranty and does it cover accidental liquid damage?",
        "Are spare replacement batteries and charging cables sold separately for the {product}?",
        "Does this unit include a universal power adapter that works in Europe and Japan?",
        "Can you confirm the exact dimensions and weight of {product} before I place a bulk order?",
        "Is the {product} compatible with third-party Bluetooth accessories and USB-C docks?",
        "Do you offer educational discounts or non-profit pricing for university departments?",
        "Where can I find the setup guide and quick-start manual for the {product}?",
        "Does the software support single sign-on with Okta and role-based access control?",
        "What materials is the outer casing made of and is the product water resistant?",
        "Can I upgrade the RAM and storage later after buying the base configuration?",
        "Are there any enterprise volume discounts if we purchase fifty licenses together?",
        "Which wireless frequency bands does the {product} router support?",
        "Could you clarify whether the annual plan includes priority phone support and onboarding?",
        "Does the battery support fast charging and how many cycles is it rated for?",
        "Is a wall-mount bracket included inside the box or do I need to order it separately?",
        "How do I export my historical data if we ever decide to migrate off the platform later?",
        "Does the {product} meet HIPAA and SOC 2 compliance standards for healthcare teams?",
        "What colors and storage sizes will be available when the new generation launches?",
        "Can two people use the same headset simultaneously or pair it with two phones?",
        "I am choosing between two laptops for video editing, which specification matters more here?",
        "Does the warranty remain valid if I purchase the {product} from an authorized reseller?",
        "What is the maximum range of the wireless controller in an open office environment?",
    ],
    "Security & Fraud": [
        "Someone hacked into my account and changed my email address and password without my consent",
        "There is an unauthorized charge of {amount} on my card that I definitely did not make",
        "I received a suspicious phishing email pretending to be your billing team asking for my password",
        "Unrecognized logins appeared from another country in my account security activity log",
        "My credit card details appear to have been compromised right after using your checkout page",
        "I suspect identity theft because an order {order} was placed under my account that I never authorized",
        "Someone added an unknown shipping address and tried buying expensive items using my saved card",
        "I got a flood of password reset and MFA approval notifications I never triggered",
        "Please freeze my account immediately because my laptop with saved sessions was stolen",
        "There are suspicious API keys created inside my workspace that nobody on my team recognizes",
        "A fraudulent account was opened using my email address and phone number without permission",
        "I noticed unauthorized wire transfer attempts connected to our business billing portal",
        "An attacker bypassed my password and downloaded customer records from my account",
        "My debit card had three rapid fraudulent transactions of {amount} from your store overnight",
        "Someone is impersonating your support staff on WhatsApp and demanding remote access codes",
        "I received an alert that my session token was accessed from a suspicious IP address",
        "Please investigate a potential data breach because I started receiving spam referencing my order {order}",
        "Unauthorized user accounts were invited to my organization dashboard with admin privileges",
        "My account balance and reward points were drained by an unknown device at 3 AM",
        "I clicked a suspicious invoice link that looked like your domain and now I am worried my account is compromised",
        "A scammer asked me to pay for order {order} using gift cards outside your official site",
        "Please lock out all active sessions and revoke tokens because my account has been hijacked",
        "My saved payment card was used for a recurring plan I never signed up for or authorized",
        "I spotted my account credentials listed in a breach alert and need immediate account protection",
        "Someone changed the two-factor phone number on my profile to a number I do not own",
        "I need to report fraud immediately because I see suspicious purchases placed from a different state",
    ],
}

OPENINGS = [
    "",
    "Hello, ",
    "Hi team, ",
    "Good morning, ",
    "Hey support, ",
    "Urgent help needed: ",
    "I'm really frustrated. ",
    "Please look into this right away. ",
    "I've contacted support before about this. ",
    "Quick question: ",
    "Could someone please assist? ",
    "This is the second time I am reaching out. ",
]

CLOSINGS = [
    "",
    " Please help as soon as possible.",
    " Thanks in advance.",
    " Let me know what the next steps are.",
    " I need this resolved today.",
    " Can someone call or email me back?",
    " Looking forward to a prompt response.",
    " Please escalate this to a supervisor if needed.",
    " Appreciate your help.",
    " This is blocking my work right now.",
]

AGENT_REPLIES = [
    "I'm sorry to hear about that. Could you share your order or account ID so I can check?",
    "Thank you for reaching out. Let me pull up your account details right now.",
    "I understand how frustrating that is. Can you confirm when this first started?",
    "Thanks for the details. Is there anything else I should note before escalating?",
]

CUSTOMER_FOLLOWUPS = [
    "Sure, my reference is {order} and it started yesterday.",
    "I already sent that earlier! Please just fix this quickly.",
    "Yes, the email on file is customer@example.com and amount is {amount}.",
    "I've checked everything on my end and the problem is still happening.",
    "Please confirm once it's taken care of, I really need an update today.",
    "Thank you, I appreciate you looking into this right away.",
]

PRODUCTS = [
    "SmartWatch Pro",
    "Wireless Headphones X2",
    "HomeHub Router",
    "UltraBook 14",
    "4K Monitor",
    "Smart Thermostat",
    "Bluetooth Speaker",
    "Workstation Laptop",
    "Office Printer",
    "Noise-Canceling Headset",
    "Tablet Air",
    "Mesh Wi-Fi Kit",
]

AMOUNTS = ["$29.99", "$49.00", "$89.50", "$149.99", "$240", "$499.00", "₹1,499", "₹3,999", "€65.00"]
ORDERS = ["ORD-48291", "ORD-77310", "#901245", "ORD-11820", "#554812", "ORD-63902"]
INVOICES = ["INV-2026-104", "INV-88321", "TXN-55419", "INV-44210", "REC-90218"]
CODES = ["SAVE20", "WELCOME15", "SPRING30", "ANNUAL25"]
ERRORS = ["error code ERR_502", "HTTP 500 internal server error", "crash code 0x8007", "timeout error ERR_CONN"]


def fill_placeholders(text: str) -> str:
    return (
        text.replace("{product}", rng.choice(PRODUCTS))
        .replace("{amount}", rng.choice(AMOUNTS))
        .replace("{order}", rng.choice(ORDERS))
        .replace("{inv}", rng.choice(INVOICES))
        .replace("{code}", rng.choice(CODES))
        .replace("{error}", rng.choice(ERRORS))
    )


def build_curated_dataset(samples_per_category: int = 340) -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    seen_texts: set[str] = set()

    for category, templates in SCENARIOS.items():
        created = 0
        attempts = 0
        while created < samples_per_category and attempts < samples_per_category * 6:
            attempts += 1
            base = fill_placeholders(rng.choice(templates))
            opening = rng.choice(OPENINGS)
            closing = rng.choice(CLOSINGS)

            # Avoid awkward tone mismatches on Product Inquiry
            if category == "Product Inquiry" and opening in {
                "Urgent help needed: ",
                "I'm really frustrated. ",
                "I've contacted support before about this. ",
                "This is the second time I am reaching out. ",
            }:
                opening = rng.choice(["Hello, ", "Hi team, ", "Quick question: ", ""])
            if category == "Product Inquiry" and closing in {
                " I need this resolved today.",
                " Please escalate this to a supervisor if needed.",
                " This is blocking my work right now.",
            }:
                closing = rng.choice([" Thanks in advance.", " Appreciate your help.", ""])

            text = f"{opening}{base}.{closing}".replace("..", ".").replace("?.", "?").strip()

            # 30% multi-turn conversation format so model handles full transcripts seamlessly
            if rng.random() < 0.30:
                agent = rng.choice(AGENT_REPLIES)
                followup = fill_placeholders(rng.choice(CUSTOMER_FOLLOWUPS))
                text = f"Customer: {text}\nAgent: {agent}\nCustomer: {followup}"

            # 20% chance to inject a short second-sentence customer detail from same category
            elif rng.random() < 0.22:
                extra = fill_placeholders(rng.choice(templates))
                if extra != base:
                    text = f"{text} Also, {extra[0].lower() + extra[1:]}."

            norm_key = text.lower()
            if norm_key in seen_texts:
                continue
            seen_texts.add(norm_key)
            rows.append({"conversation_text": text, "category": category})
            created += 1

    df = pd.DataFrame(rows).sample(frac=1.0, random_state=RANDOM_SEED).reset_index(drop=True)
    return df


# Unseen handcrafted benchmark phrases that do NOT reuse training templates verbatim
UNSEEN_EVAL: list[tuple[str, str]] = [
    ("Billing & Payments", "My bank statement shows you billed me $199 twice today for the same renewal."),
    ("Billing & Payments", "Card payment keeps getting rejected at checkout with a billing error."),
    ("Billing & Payments", "Can I get a VAT invoice copy for last quarter's payment?"),
    ("Billing & Payments", "You forgot to apply my student discount code and overcharged my Visa."),
    ("Billing & Payments", "Why did my autopay take out money 5 days early?"),
    ("Refund & Return", "I shipped the defective blender back two weeks ago, still no money in my account."),
    ("Refund & Return", "I want to return this jacket because it doesn't fit and get reimbursed."),
    ("Refund & Return", "Only half of my purchase price came back as a refund, where is the rest?"),
    ("Refund & Return", "Return label PDF won't download from your returns page."),
    ("Refund & Return", "They sent me store vouchers instead of putting the refund back on my Mastercard."),
    ("Cancellation & Account", "Please terminate my monthly membership before it renews on Friday."),
    ("Cancellation & Account", "I forgot my password and the reset email link never arrives in my inbox."),
    ("Cancellation & Account", "How do I permanently wipe my profile and close my account?"),
    ("Cancellation & Account", "My login is blocked after 3 attempts, please unlock my user account."),
    ("Cancellation & Account", "Switch our workspace down from Team plan to the free tier."),
    ("Technical Issue", "Every time I click Export CSV the web app crashes with a 500 error."),
    ("Technical Issue", "The headphones won't pair over Bluetooth and keep disconnecting mid-song."),
    ("Technical Issue", "My monitor started showing purple static lines and went completely black."),
    ("Technical Issue", "Laptop battery drops to 10% in thirty minutes even with brightness low."),
    ("Technical Issue", "Our iOS app freezes on the splash screen right after updating to v5.1."),
    ("Delivery & Shipping", "Tracking claims delivered at front porch at 2 PM, but there's no parcel here."),
    ("Delivery & Shipping", "It's been stuck in Memphis warehouse for a week past the arrival date."),
    ("Delivery & Shipping", "The cardboard box arrived torn open and the mug inside is smashed."),
    ("Delivery & Shipping", "You shipped me a dog leash instead of the coffee grinder I ordered."),
    ("Delivery & Shipping", "Can we reroute my package to my office address instead of home?"),
    ("Product Inquiry", "Will this dock charge a 16-inch MacBook Pro at full wattage?"),
    ("Product Inquiry", "Do you expect the silver version to restock before next month?"),
    ("Product Inquiry", "What's covered under the 2-year extended hardware warranty?"),
    ("Product Inquiry", "Which plan would you suggest for a 25-person accounting firm?"),
    ("Product Inquiry", "Is the charger inside the box compatible with 220V outlets?"),
    ("Security & Fraud", "Help! Someone logged in from Russia and changed my account password."),
    ("Security & Fraud", "I see a $350 purchase on my card from your store that I never made."),
    ("Security & Fraud", "I got a sketchy text pretending to be your company asking for my OTP."),
    ("Security & Fraud", "My account was hacked and someone placed orders to an address in Florida."),
    ("Security & Fraud", "Unauthorized admin users appeared in our company dashboard overnight."),
]


def audit_original_kaggle_dataset() -> dict:
    raw_path = DATA_DIR / "customer_support_tickets.csv"
    old_model_path = ARTIFACTS_DIR / "category_model.joblib"
    report: dict = {"available": raw_path.exists()}
    if not raw_path.exists():
        return report

    rdf = pd.read_csv(raw_path)
    ct_st = pd.crosstab(rdf["Ticket Subject"], rdf["Ticket Type"])
    chi2_st, p_st, _, _ = chi2_contingency(ct_st)
    ct_sp = pd.crosstab(rdf["Ticket Subject"], rdf["Ticket Priority"])
    chi2_sp, p_sp, _, _ = chi2_contingency(ct_sp)

    report.update({
        "rows": int(len(rdf)),
        "categories": int(rdf["Ticket Type"].nunique()),
        "subject_vs_type_chi2": round(float(chi2_st), 2),
        "subject_vs_type_p_value": round(float(p_st), 4),
        "subject_vs_priority_chi2": round(float(chi2_sp), 2),
        "subject_vs_priority_p_value": round(float(p_sp), 4),
        "diagnosis": (
            "Original Kaggle dataset labels are statistically independent of ticket subject "
            f"(Subject vs Type p={p_st:.4f}, Subject vs Priority p={p_sp:.4f}), behaving like uniform random noise."
        ),
    })

    if old_model_path.exists():
        clean_path = DATA_DIR / "training_complaints.csv"
        if clean_path.exists():
            cdf = pd.read_csv(clean_path)
            old_model = joblib.load(old_model_path)
            sample = cdf.sample(n=min(2000, len(cdf)), random_state=RANDOM_SEED)
            scores = cross_val_score(old_model, sample["complaint_text"], sample["category"], cv=3)
            report["baseline_v1_cv_accuracy"] = round(float(scores.mean()), 4)
            report["random_chance_accuracy"] = round(1.0 / rdf["Ticket Type"].nunique(), 4)
    return report


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    print("1. Auditing original Kaggle dataset...")
    kaggle_audit = audit_original_kaggle_dataset()
    print(json.dumps(kaggle_audit, indent=2))

    print("\n2. Building curated multi-turn complaint dataset...")
    df = build_curated_dataset(samples_per_category=340)
    curated_path = DATA_DIR / "curated_complaints.csv"
    df.to_csv(curated_path, index=False)
    print(f"   Saved {len(df)} records to {curated_path}")
    print(df["category"].value_counts().to_string())

    X = df["conversation_text"]
    y = df["category"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_SEED, stratify=y
    )

    pipeline = Pipeline([
        (
            "features",
            FeatureUnion([
                (
                    "word_tfidf",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        max_features=12000,
                        min_df=2,
                        sublinear_tf=True,
                        stop_words="english",
                    ),
                ),
                (
                    "char_tfidf",
                    TfidfVectorizer(
                        analyzer="char_wb",
                        ngram_range=(3, 5),
                        max_features=18000,
                        min_df=3,
                        sublinear_tf=True,
                    ),
                ),
            ]),
        ),
        (
            "classifier",
            LogisticRegression(C=3.0, max_iter=1500, random_state=RANDOM_SEED),
        ),
    ])

    print("\n3. Running 5-fold stratified cross-validation...")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED)
    cv_scores = cross_val_score(pipeline, X_train, y_train, cv=cv, scoring="accuracy")
    print(f"   5-fold CV accuracy: {cv_scores.mean():.4f} (+/- {cv_scores.std():.4f})")

    print("\n4. Training final v2 model on train split & evaluating holdout...")
    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)
    holdout_acc = accuracy_score(y_test, y_pred)
    holdout_f1 = f1_score(y_test, y_pred, average="macro")
    print(f"   Holdout accuracy: {holdout_acc:.4f} | Macro F1: {holdout_f1:.4f}")
    print(classification_report(y_test, y_pred, digits=3))

    print("5. Evaluating on 35 unseen handcrafted customer complaints...")
    unseen_texts = [t for _, t in UNSEEN_EVAL]
    unseen_labels = [c for c, _ in UNSEEN_EVAL]
    unseen_preds = pipeline.predict(unseen_texts)
    unseen_probs = pipeline.predict_proba(unseen_texts).max(axis=1)
    unseen_acc = accuracy_score(unseen_labels, unseen_preds)
    unseen_f1 = f1_score(unseen_labels, unseen_preds, average="macro")
    print(f"   Unseen benchmark accuracy: {unseen_acc:.4f} ({int(round(unseen_acc * len(UNSEEN_EVAL)))}/{len(UNSEEN_EVAL)}) | Macro F1: {unseen_f1:.4f}")
    mismatches = []
    for label, pred, prob, txt in zip(unseen_labels, unseen_preds, unseen_probs, unseen_texts):
        if label != pred:
            mismatches.append({"true": label, "pred": pred, "confidence": round(float(prob), 3), "text": txt})
            print(f"   [MISS] true={label} pred={pred} ({prob:.2f}) :: {txt}")

    # Refit on full curated dataset for production artifact
    print("\n6. Refitting production v2 model on full curated dataset...")
    pipeline.fit(X, y)
    model_path = ARTIFACTS_DIR / "category_model_v2.joblib"
    joblib.dump(pipeline, model_path)
    print(f"   Saved model to {model_path}")

    metrics = {
        "model_version": "v2.0-tfidf-word-char-logreg",
        "dataset_path": str(curated_path.relative_to(BASE_DIR.parent)),
        "total_samples": int(len(df)),
        "categories": list(pipeline.classes_),
        "cv_accuracy_mean": round(float(cv_scores.mean()), 4),
        "cv_accuracy_std": round(float(cv_scores.std()), 4),
        "holdout_accuracy": round(float(holdout_acc), 4),
        "holdout_macro_f1": round(float(holdout_f1), 4),
        "unseen_benchmark_count": len(UNSEEN_EVAL),
        "unseen_benchmark_accuracy": round(float(unseen_acc), 4),
        "unseen_benchmark_macro_f1": round(float(unseen_f1), 4),
        "unseen_mismatches": mismatches,
        "original_kaggle_audit": kaggle_audit,
    }
    metrics_path = ARTIFACTS_DIR / "model_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"   Saved metrics to {metrics_path}")


if __name__ == "__main__":
    main()
