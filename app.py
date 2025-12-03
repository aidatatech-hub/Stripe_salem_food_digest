# ============================================
# STREAMLIT INVOICE APP WITH 5% APPLICATION FEE
# FIXED VERSION - Invoice items properly attached
# ============================================
# 
# SETUP:
# 1. pip install streamlit stripe
# 2. Create a file called app.py and paste this code
# 3. Run: streamlit run app.py
#
# ============================================

import streamlit as st
import stripe

# Page config
st.set_page_config(
    page_title="Invoice Creator",
    page_icon="💰",
    layout="centered"
)

st.title("💰 Invoice Creator")
st.markdown("Create invoices on behalf of connected accounts with automatic platform fee")

# Sidebar for API configuration
st.sidebar.header("⚙️ Configuration")

platform_secret_key = st.sidebar.text_input(
    "Platform Secret Key (YOUR key)",
    type="password",
    placeholder="sk_test_... (from your main account)"
)

connected_account_id = st.sidebar.text_input(
    "Connected Account ID",
    placeholder="acct_... (the connected account)"
)

platform_fee_percent = st.sidebar.slider(
    "Platform Fee %",
    min_value=1,
    max_value=30,
    value=5
)

st.sidebar.markdown("---")
st.sidebar.markdown("**How it works:**")
st.sidebar.markdown("""
1. Uses YOUR platform's secret key
2. Creates invoice ON the connected account
3. Connected account pays all Stripe fees
4. You receive your platform fee automatically
""")

# Main form
st.header("📝 Invoice Details")

col1, col2 = st.columns(2)

with col1:
    customer_name = st.text_input("Customer Name", placeholder="John Doe")
    customer_email = st.text_input("Customer Email", placeholder="john@example.com")

with col2:
    invoice_amount = st.number_input(
        "Invoice Amount ($)",
        min_value=1.00,
        max_value=100000.00,
        value=100.00,
        step=0.01
    )
    days_until_due = st.number_input(
        "Days Until Due",
        min_value=1,
        max_value=90,
        value=30
    )

description = st.text_area(
    "Invoice Description",
    placeholder="Services rendered - December 2024"
)

# Calculate fees
if invoice_amount > 0:
    platform_fee = invoice_amount * (platform_fee_percent / 100)
    stripe_fee_estimate = (invoice_amount * 0.029) + 0.30
    connected_account_receives = invoice_amount - platform_fee - stripe_fee_estimate
    
    st.markdown("---")
    st.subheader("💵 Fee Breakdown (Estimate)")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Invoice", f"${invoice_amount:.2f}")
    with col2:
        st.metric(f"Your Platform Fee ({platform_fee_percent}%)", f"${platform_fee:.2f}")
    with col3:
        st.metric("Connected Account Gets", f"~${connected_account_receives:.2f}")
    
    st.caption("*Connected account pays Stripe fees (~2.9% + $0.30). Your platform pays nothing.")

st.markdown("---")

# Create invoice button
if st.button("🚀 Create & Send Invoice", type="primary", use_container_width=True):
    
    # Validation
    if not platform_secret_key:
        st.error("❌ Please enter your Platform Secret Key in the sidebar")
    elif not connected_account_id:
        st.error("❌ Please enter the Connected Account ID in the sidebar")
    elif not connected_account_id.startswith("acct_"):
        st.error("❌ Connected Account ID should start with 'acct_'")
    elif not customer_name or not customer_email:
        st.error("❌ Please enter customer name and email")
    elif not description:
        st.error("❌ Please enter an invoice description")
    else:
        try:
            # Initialize Stripe with PLATFORM's secret key
            stripe.api_key = platform_secret_key
            
            with st.spinner("Creating invoice..."):
                
                # Step 1: Create or find customer ON THE CONNECTED ACCOUNT
                existing_customers = stripe.Customer.list(
                    email=customer_email, 
                    limit=1,
                    stripe_account=connected_account_id
                )
                
                if existing_customers.data:
                    customer = existing_customers.data[0]
                    st.info(f"📋 Using existing customer: {customer.id}")
                else:
                    customer = stripe.Customer.create(
                        email=customer_email,
                        name=customer_name,
                        stripe_account=connected_account_id
                    )
                    st.success(f"✅ Created new customer: {customer.id}")
                
                # Calculate amounts in cents
                amount_cents = int(invoice_amount * 100)
                fee_cents = int(platform_fee * 100)
                
                # Step 2: Create the DRAFT invoice FIRST (with auto_advance=False)
                invoice = stripe.Invoice.create(
                    customer=customer.id,
                    collection_method="send_invoice",
                    days_until_due=days_until_due,
                    application_fee_amount=fee_cents,
                    auto_advance=False,  # Keep as draft so we can add items
                    stripe_account=connected_account_id
                )
                st.success(f"✅ Created draft invoice: {invoice.id}")
                
                # Step 3: Create invoice item and ATTACH it to the invoice
                invoice_item = stripe.InvoiceItem.create(
                    customer=customer.id,
                    amount=amount_cents,
                    currency="usd",
                    description=description,
                    invoice=invoice.id,  # THIS IS THE KEY - attach to the invoice!
                    stripe_account=connected_account_id
                )
                st.success(f"✅ Added line item: ${invoice_amount:.2f} - {description}")
                
                # Step 4: Finalize the invoice (locks it for payment)
                finalized_invoice = stripe.Invoice.finalize_invoice(
                    invoice.id,
                    stripe_account=connected_account_id
                )
                st.success(f"✅ Invoice finalized - Amount: ${finalized_invoice.amount_due / 100:.2f}")
                
                # Step 5: Send the invoice
                sent_invoice = stripe.Invoice.send_invoice(
                    invoice.id,
                    stripe_account=connected_account_id
                )
                st.success("✅ Invoice sent!")
                
                # Show success message with details
                st.markdown("---")
                st.success("🎉 Invoice Created and Sent Successfully!")
                
                st.markdown(f"""
                **Invoice Details:**
                - **Invoice ID:** `{sent_invoice.id}`
                - **Invoice Number:** `{sent_invoice.number}`
                - **Customer:** {customer_name} ({customer_email})
                - **Amount Due:** ${sent_invoice.amount_due / 100:.2f}
                - **Your Platform Fee:** ${platform_fee:.2f}
                - **Status:** {sent_invoice.status}
                - **Created On:** Connected Account `{connected_account_id}`
                """)
                
                if sent_invoice.hosted_invoice_url:
                    st.markdown(f"### [🔗 View Invoice]({sent_invoice.hosted_invoice_url})")
                
                st.info("""
                **What happens when customer pays:**
                - Payment goes to connected account
                - Stripe fees deducted from connected account
                - Your platform fee automatically sent to you
                - You pay nothing!
                """)
                
        except stripe.error.StripeError as e:
            st.error(f"❌ Stripe Error: {e.user_message if hasattr(e, 'user_message') else str(e)}")
            if hasattr(e, 'error'):
                st.error(f"Details: {e.error}")
        except Exception as e:
            st.error(f"❌ Error: {str(e)}")

# Footer
st.markdown("---")
st.caption("Built for invoice creation with automatic platform fee collection via Stripe Connect Direct Charges")