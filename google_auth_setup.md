# Setting up Google Drive API (OAuth 2.0)

This guide describes step-by-step how to enable access to the Google Drive API, create credentials, and correctly configure your project in the Google Cloud Console to avoid the `403: access_denied` error.

---

## 1. Project Creation and API Activation

1. Visit the [Google Cloud Console](https://console.cloud.google.com/).
2. In the top bar, click the project selection dropdown and choose **New Project**. Name it (e.g. `DifCopyGoogleDisk`) and create it.
3. In the left menu, navigate to **APIs & Services** > **Library**.
4. Search for **Google Drive API**.
5. Click on the API in the results and press the **Enable** button.

---

## 2. Google Auth Platform Configuration (OAuth Consent Screen)

Google recently updated its user interface, and the consent screen settings are now located in the left menu under the **Google Auth Platform** section. You must configure settings across three tabs:

### A. Branding
1. Click **Branding** in the left menu.
2. Click **Configure** (if configuring for the first time) or edit your existing settings.
3. Fill in the required fields:
   - **App name**: e.g., `DifCopy`
   - **User support email**: Choose your email address.
   - **Developer contact information**: Enter your email address again.
4. Click **Save**.

### B. Data Access (Scopes)
1. Click **Data Access** in the left menu.
2. Click the **Add or Remove Scopes** button.
3. In the right panel, search the table and check the first checkbox with the scope:
   - **Scope**: `.../auth/drive`
   - **User-facing description**: *See, edit, create, and delete all of your Google Drive files*
4. Scroll down and click **Save** / **Update**.

### C. Audience (Test Users)
> [!IMPORTANT]
> If you skip this step, you will encounter the **Error 403: access_denied (app has not completed verification)** when attempting to log in. Since the app is in Testing mode, you must explicitly whitelist your email address.

1. Click **Audience** in the left menu.
2. In the **Test users** section, click **+ Add Users**.
3. Enter the email address you will use to log in when running the script (e.g., `your-email@gmail.com`).
4. Click **Save**.

---

## 3. Creating and Downloading Credentials

1. Go to the **Clients** tab in the left menu (or click the large **Create OAuth client** button on the Overview page).
2. Click **+ Create Credentials** and select **OAuth client ID**.
3. For **Application type**, choose **Desktop app**.
4. Name the client (e.g., `DifCopy Client`) and click **Create**.
5. A confirmation dialog will appear. Click **Download JSON**.
6. Rename the downloaded file to **`credentials.json`** and place it in the project root folder next to the Python script (`gdrive_sync.py`).

Everything is now ready for the first execution and login!
