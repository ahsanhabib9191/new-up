# Meta App Review Submission Guide - Shothik AI

**App Name**: Shothik AI  
**App ID**: 1398789734753536  
**Target Markets**: Bangladesh, Pakistan, India (South Asia first-mover)  
**Unique Value**: Local currency optimization for BDT, PKR, INR ad spend

---

## 1. Use Case Description (For App Review Form)

### Short Description (Under 500 characters)
```
Shothik AI helps marketing agencies in South Asia manage multiple client Facebook/Instagram ad accounts from a single dashboard. Agencies connect their clients' ad accounts, view campaign performance in local currencies (BDT, PKR, INR), and receive AI-powered optimization recommendations. The platform syncs campaign data to display spend, reach, and conversions - enabling agencies to serve more clients efficiently.
```

### Detailed Use Case (For Extended Description)
```
Shothik AI is a B2B SaaS platform for marketing agencies and media buyers operating in Bangladesh, Pakistan, and India.

PROBLEM WE SOLVE:
Marketing agencies in South Asia manage 10-50+ client ad accounts. They currently:
- Log into each Business Manager separately
- Manually export data to Excel for client reports  
- Convert USD metrics to local currency for billing
- Miss optimization opportunities due to time constraints

OUR SOLUTION:
1. Agency connects their Meta Business Manager via OAuth
2. We sync campaign, ad set, and ad performance data
3. Dashboard shows all clients' metrics in one view with local currency
4. AI analyzes performance and suggests: pause underperformers, scale winners, refresh fatigued creatives

WHO USES IT:
- Marketing agencies with 5-50 employees
- Freelance media buyers managing multiple clients
- In-house marketing teams at e-commerce companies

WE DO NOT:
- Access personal user data or profiles
- Post content on behalf of users
- Access Messenger, comments, or social interactions
- Store or process end-user (ad viewer) personal data
```

---

## 2. Permission Justifications

### ads_read
**Why we need it:**
```
We need ads_read to display campaign performance metrics to agency users. When an agency connects their Business Manager, we fetch:
- Campaign names, status, and objectives
- Ad set targeting summaries (age ranges, locations - not individual user data)
- Ad creative thumbnails and copy
- Performance metrics: impressions, reach, clicks, conversions, spend

This data is displayed in our dashboard so agencies can monitor all their clients' campaigns in one place without logging into each account separately.
```

**In-product behavior:**
```
1. User clicks "Connect Facebook" button
2. OAuth flow requests ads_read permission
3. After authorization, we fetch their accessible ad accounts
4. User selects which accounts to sync
5. Dashboard populates with campaign data from those accounts
6. Data refreshes every 15 minutes to show current performance
```

### ads_management
**Why we need it:**
```
We need ads_management to allow agencies to act on AI optimization recommendations directly from our dashboard. Specific actions:
- Pause underperforming campaigns/ad sets
- Resume paused campaigns
- Adjust daily budgets based on performance

This saves agencies from switching to Ads Manager to make routine optimizations. All changes are initiated by the user - we never auto-modify campaigns without explicit user action.
```

**In-product behavior:**
```
1. AI engine analyzes campaign performance
2. Dashboard shows recommendation: "Pause Ad Set X - CPA increased 40% over 7 days"
3. User clicks "Apply" button next to recommendation
4. Confirmation modal shows exactly what will change
5. User confirms, we call Ads API to pause the ad set
6. Change is logged in our optimization history
```

### business_management
**Why we need it:**
```
We need business_management to:
1. List all ad accounts the user has access to in their Business Manager
2. Determine which accounts the agency can manage (vs view-only)
3. Display proper account names and business context in our UI

Without this, we cannot show users which of their client accounts are available to connect.
```

**In-product behavior:**
```
1. After OAuth, we call the Business Manager API
2. Fetch list of ad accounts associated with the business
3. Display account names in "Select Accounts to Sync" screen
4. User checks which accounts to import
5. We only sync the accounts they explicitly select
```

---

## 3. Data Handling Documentation

### What Data We Store

| Data Type | Storage Location | Encryption | Retention |
|-----------|------------------|------------|-----------|
| OAuth Access Tokens | MongoDB (encrypted) | AES-256-GCM | Until user disconnects |
| Campaign/Ad Data | MongoDB | At-rest encryption | 90 days rolling |
| Performance Metrics | MongoDB | At-rest encryption | 90 days rolling |
| User Email (for login) | MongoDB | Hashed | Until account deletion |

### What We DO NOT Store
- Personal data of ad viewers/audiences
- Individual user targeting information
- Pixel/conversion event details with PII
- Messenger conversations
- Comments or social interactions

### Token Security
```
- Access tokens encrypted with AES-256-GCM before database storage
- Encryption key stored in environment variables, not in code
- Tokens transmitted only over HTTPS
- 60-day token expiry with proactive rotation at day 55
- Token revoked immediately upon user disconnect
```

### Data Deletion Process
```
When user clicks "Disconnect Account":
1. OAuth token is immediately revoked via Meta API
2. Encrypted token deleted from our database
3. All synced campaign data for that account is purged
4. Deletion logged for compliance audit trail
5. Process completes within 24 hours

When user requests full account deletion:
1. All connected Meta accounts disconnected (tokens revoked)
2. User profile and all associated data permanently deleted
3. Email confirmation sent to user
4. Data unrecoverable after 7-day grace period
```

### User Consent Flow
```
1. User creates Shothik AI account (email/password)
2. Dashboard shows "Connect Facebook Business" CTA
3. User clicks, sees Facebook OAuth screen with permissions listed
4. User explicitly approves permissions on Facebook
5. User returns to our app, selects specific accounts to sync
6. User can disconnect any account at any time from Settings
```

---

## 4. Screencast Script (For Review Video)

### Video Structure (Aim for 3-5 minutes)

**[0:00-0:30] Introduction**
```
"This is Shothik AI, a campaign management platform for marketing agencies. I'll demonstrate how agencies use our platform to monitor and optimize their clients' Facebook ad campaigns."
```

**[0:30-1:30] OAuth Connection Flow**
```
"First, I'll connect a Facebook Business Manager account."

SHOW:
1. Click "Connect Facebook" button
2. Facebook OAuth popup appears
3. Point out the permissions being requested
4. Click "Continue" on Facebook
5. Return to Shothik AI
6. Show account selection screen
7. Select 2-3 accounts to sync
8. Click "Start Sync"
```

**[1:30-2:30] Dashboard & Data Display**
```
"Now the dashboard shows campaign data from the connected accounts."

SHOW:
1. Multi-account overview with spend in local currency (BDT/PKR)
2. Click into one account
3. Show campaign list with status, spend, results
4. Click into one campaign to show ad sets
5. Show performance metrics: CTR, CPC, conversions
```

**[2:30-3:30] Optimization Action (ads_management)**
```
"Our AI identified an underperforming ad set. I'll show how the user applies this recommendation."

SHOW:
1. Navigate to Recommendations tab
2. Show recommendation card with reasoning
3. Click "Apply" button
4. Show confirmation modal with details
5. Click "Confirm"
6. Show success message
7. Navigate to the ad set - show it's now paused
```

**[3:30-4:00] Disconnect Flow**
```
"Users can disconnect accounts at any time."

SHOW:
1. Go to Settings > Connected Accounts
2. Click "Disconnect" next to an account
3. Show confirmation: "This will revoke access and delete synced data"
4. Click Confirm
5. Account removed from list
```

**[4:00-4:30] Closing**
```
"That's how Shothik AI helps agencies manage multiple client ad accounts efficiently. All data handling follows Meta's security requirements. Thank you."
```

---

## 5. Production URLs (For Meta App Dashboard)

After deploying to your production domain (shothik.ai):

| Setting | URL |
|---------|-----|
| Site URL | `https://shothik.ai/` |
| App Domains | `shothik.ai` |
| Privacy Policy URL | `https://shothik.ai/privacy-policy` |
| Terms of Service URL | `https://shothik.ai/terms-of-service` |
| Data Deletion Callback | `https://shothik.ai/api/facebook/data-deletion` |
| Data Deletion Instructions | `https://shothik.ai/data-deletion` |

---

## 6. Pre-Submission Checklist

### Required Before Submission
- [ ] Privacy Policy URL live and accessible
- [ ] Terms of Service URL live and accessible
- [ ] Data Deletion Instructions URL (or callback endpoint)
- [ ] App Icon uploaded (1024x1024) - see `public/app-icon.png`
- [ ] App Category selected (Business/Advertising)
- [ ] Business Verification completed (if required for permissions)
- [ ] Testing instructions ready - see `docs/testing-instructions.md`

### Privacy Policy Must Include
- [ ] What data you collect from Facebook
- [ ] How you use that data
- [ ] How long you retain it
- [ ] How users can request deletion
- [ ] Third parties you share data with (if any)
- [ ] Contact information for privacy questions

### Technical Readiness
- [ ] OAuth flow works end-to-end
- [ ] Data sync populates dashboard correctly
- [ ] At least one "write" action works (pause campaign)
- [ ] Disconnect flow revokes token and deletes data
- [ ] Error states handled gracefully

---

## 7. Common Rejection Reasons & How We Avoid Them

| Rejection Reason | Our Mitigation |
|------------------|----------------|
| "Use case not clear" | Specific agency use case with local currency angle |
| "Permissions not justified" | Each permission mapped to specific in-app action |
| "Demo doesn't match description" | Screencast follows exact flows described |
| "Data handling unclear" | Explicit table of what's stored, how, and for how long |
| "No deletion process" | Step-by-step deletion flow documented and shown |
| "Requesting unnecessary permissions" | Only 3 permissions, all clearly needed |

---

## 8. Reviewer Notes (Optional Submission Field)

```
Shothik AI is designed for marketing agencies in South Asia (Bangladesh, Pakistan, India) who need to manage multiple client ad accounts with local currency visibility.

Key points for review:
1. We only request ads_read, ads_management, and business_management - the minimum needed for our use case
2. All campaign modifications require explicit user confirmation
3. We do not access personal user data, Messenger, or social features
4. Token security follows Meta's recommended practices (encrypted storage, HTTPS only)
5. Users can disconnect and delete data at any time

Our target users are professional agencies, not individual consumers. The platform helps them serve more clients efficiently while maintaining proper oversight of each account.

Thank you for reviewing our application.
```
