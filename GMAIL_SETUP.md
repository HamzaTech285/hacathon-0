# Gmail API Setup Guide

Follow these steps to set up Gmail API access for your Digital FTE AI Employee.

## Step 1: Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click **Select a project** (top bar) > **New Project**
3. Name it: `Digital-FTE-Gmail` (or any name you prefer)
4. Click **Create**
5. Make sure the new project is selected

## Step 2: Enable the Gmail API

1. In the Google Cloud Console, go to **APIs & Services > Library**
2. Search for **"Gmail API"**
3. Click on **Gmail API** in the results
4. Click **Enable**

## Step 3: Configure OAuth Consent Screen

1. Go to **APIs & Services > OAuth consent screen**
2. Select **External** user type (or **Internal** if using Google Workspace)
3. Click **Create**
4. Fill in:
   - **App name:** `Digital FTE Email Manager`
   - **User support email:** Your email address
   - **Developer contact:** Your email address
5. Click **Save and Continue**
6. On the **Scopes** page, click **Add or Remove Scopes**
   - Search for `gmail.readonly`
   - Check `https://www.googleapis.com/auth/gmail.readonly`
   - Click **Update**
7. Click **Save and Continue**
8. On the **Test users** page, click **+ Add Users**
   - Add your Gmail address
   - Click **Save and Continue**
9. Click **Back to Dashboard**

## Step 4: Create OAuth Credentials

1. Go to **APIs & Services > Credentials**
2. Click **+ CREATE CREDENTIALS > OAuth client ID**
3. Application type: **Desktop app**
4. Name: `Digital FTE Desktop`
5. Click **Create**
6. Click **DOWNLOAD JSON** on the popup
7. **Save the file as `credentials.json`** in your project root (`C:\Digital-FTE-Vault\`)

## Step 5: Authorize Your App

Run the setup script to complete the OAuth flow:

```bash
uv run python watchers/setup_gmail_auth.py
```

This will:
1. Open your browser to Google's consent page
2. Ask you to sign in and authorize the app
3. Save a `token.json` file for future use

## Step 6: Run the Gmail Watcher

```bash
# Single check (test mode)
uv run python watchers/gmail_watcher.py --once

# Dry run (see what would be created without creating files)
uv run python watchers/gmail_watcher.py --dry-run --once

# Continuous monitoring (production mode)
uv run python watchers/gmail_watcher.py

# Custom query
uv run python watchers/gmail_watcher.py --query "is:unread from:boss@company.com" --once
```

## Troubleshooting

### "redirect_uri_mismatch" error
- Make sure you selected **Desktop app** as the application type in Step 4
- If you selected Web Application, delete the credential and recreate as Desktop app

### "access_denied" error
- Make sure you added your Gmail address as a **Test user** in Step 3
- The OAuth consent screen must have your email listed

### "invalid_client" error
- Re-download the `credentials.json` file from Google Cloud Console
- Make sure you're using the correct file (not renamed or edited)

### Token refresh failures
- Delete `token.json` and run the setup script again:
  ```bash
  del token.json
  uv run python watchers/setup_gmail_auth.py
  ```

### "No module named 'google'" error
- Run `uv sync` to install dependencies
- Make sure you're running from the project root directory

### Gmail API returns 403 Forbidden
- Check that Gmail API is **enabled** in your Google Cloud project
- Verify OAuth consent screen is configured
- Make sure the scope `gmail.readonly` is listed

## Security Notes

- **NEVER** commit `credentials.json` or `token.json` to git (already in `.gitignore`)
- The `token.json` file contains access to your Gmail - keep it secure
- The app only requests **read-only** access (`gmail.readonly`)
- Rotate credentials periodically via Google Cloud Console
