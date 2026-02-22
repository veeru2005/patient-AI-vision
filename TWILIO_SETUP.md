# 📱 Twilio SMS Setup Guide — AI Patient Vision System

## Overview
This system sends **real-time SMS alerts** to caregivers and doctors when critical events are detected (apnea, unconsciousness, etc.) using the **Twilio** messaging API.

---

## Step 1: Create a Twilio Account (Free)

1. Go to **[https://www.twilio.com/try-twilio](https://www.twilio.com/try-twilio)**
2. Sign up with your email (free trial gives you **$15 credits** — enough for 100+ SMS messages)
3. Verify your email and phone number

---

## Step 2: Get Your Credentials

1. Log in to the **Twilio Console**: [https://console.twilio.com/](https://console.twilio.com/)
2. On the dashboard, you will see:

   | Field               | Where to Find                          |
   |---------------------|----------------------------------------|
   | **Account SID**     | Dashboard → top of page (starts with `AC...`) |
   | **Auth Token**      | Dashboard → click "Show" next to Auth Token    |

3. Copy both values — you'll need them in Step 4.

---

## Step 3: Get a Twilio Phone Number

1. In the Twilio Console, go to: **Phone Numbers → Manage → Buy a Number**
   - Or use the link: [https://console.twilio.com/us1/develop/phone-numbers/manage/incoming](https://console.twilio.com/us1/develop/phone-numbers/manage/incoming)
2. Click **"Buy a Number"** (free with trial credits)
3. Choose any number with **SMS capability** ✅
4. Copy this number (format: `+1XXXXXXXXXX`)

---

## Step 4: Verify Recipient Numbers (Trial Account Requirement)

> ⚠️ **Important**: On a Twilio trial account, you can ONLY send SMS to **verified phone numbers**.

1. Go to: **Phone Numbers → Manage → Verified Caller IDs**
   - Link: [https://console.twilio.com/us1/develop/phone-numbers/manage/verified](https://console.twilio.com/us1/develop/phone-numbers/manage/verified)
2. Click **"Add a new Caller ID"**
3. Enter the caregiver's / doctor's phone number
4. They will receive a verification code via SMS — enter it to verify
5. Repeat for all recipient numbers

---

## Step 5: Configure Your `.env` File

Open the `.env` file in your project root and fill in:

```env
# ── Twilio SMS Configuration ─────────────────────────────────
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx    # From Step 2
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx        # From Step 2  
TWILIO_FROM_NUMBER=+1234567890                           # From Step 3 (your Twilio number)
CAREGIVER_PHONE=+1234567890                              # Verified caregiver number from Step 4
DOCTOR_PHONE=+1234567890                                 # Verified doctor number from Step 4
SMS_ENABLED=True                                         # Set to True to enable SMS
```

### Example with real format:
```env
TWILIO_ACCOUNT_SID=AC1234567890abcdef1234567890abcdef
TWILIO_AUTH_TOKEN=abcdef1234567890abcdef1234567890
TWILIO_FROM_NUMBER=+14155551234
CAREGIVER_PHONE=+919876543210
DOCTOR_PHONE=+919876543211
SMS_ENABLED=True
```

---

## Step 6: Test SMS

1. Start the application:
   ```bash
   python app.py
   ```
2. Open `http://localhost:5173`
3. Click the **"📱 Test SMS"** button on the dashboard
4. Check the recipient phone for the test message
5. Check the terminal for success/error logs

---

## When Are SMS Alerts Sent?

| Event                    | Severity   | SMS Sent? |
|--------------------------|------------|-----------|
| Apnea detected (>10s)   | CRITICAL   | ✅ Yes    |
| Patient unconscious      | CRITICAL   | ✅ Yes    |
| Face down (suffocation)  | CRITICAL   | ✅ Yes    |
| Hypopnea (low breathing) | WARNING   | ❌ No     |
| Drowsiness detected      | WARNING   | ❌ No     |
| Mouth open               | INFO      | ❌ No     |
| Head tilted              | WARNING   | ❌ No     |

> Only **CRITICAL** and **EMERGENCY** severity alerts trigger SMS notifications.
> There is a **30-second cooldown** between same alert types to prevent spam.

---

## Troubleshooting

| Issue                          | Solution                                                      |
|--------------------------------|---------------------------------------------------------------|
| "SMS failed" in terminal       | Check Account SID and Auth Token are correct                  |
| "Twilio not configured"        | Make sure `SMS_ENABLED=True` in `.env`                        |
| "Unable to create message"     | Recipient number not verified (trial account limitation)      |
| "Authenticate" error           | Auth Token is wrong — re-copy from Twilio console             |
| SMS sent but not received      | Check phone number format (must include country code: +91...) |
| Want to send to more numbers   | Add more verified numbers and update `.env`                   |

---

## Costs

| Plan         | Cost     | SMS Limit                    |
|--------------|----------|------------------------------|
| Trial        | Free     | $15 credits (~100-150 SMS)   |
| Pay-as-you-go| ~$0.0079/SMS (US) | Unlimited             |

> The free trial is more than enough for a hackathon demo!

---

## Upgrading for Production

To remove the trial account limitations (verified numbers only):
1. Go to Twilio Console → **Billing** → **Upgrade**
2. Add a payment method
3. After upgrading, you can send SMS to **any** phone number

---

## Security Notes

- **Never commit your `.env` file** to version control
- Add `.env` to your `.gitignore`
- In production, use environment variables or a secrets manager
- Rotate your Auth Token periodically from the Twilio Console
