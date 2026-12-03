# Fieldnotes — Django personal blog CMS

A server-rendered blog and lightweight CMS built with Django templates and forms. It includes author profiles, rich-text posts, draft/publish/schedule states, categories and tags, moderated comments, email subscriptions, RSS, sitemap, and per-session visitor counting.

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Configure environment values by copying the example, setting a private `DJANGO_SECRET_KEY`, and entering SMTP credentials:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set a unique secret before deployment and set `DJANGO_DEBUG=0`. Configure `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and the appropriate TLS/SSL option for your mail provider. Use a provider-issued app password where required; never commit real credentials. For local testing without SMTP, set `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` to print emails to the development server console.

4. Apply database migrations and create an admin account:

   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

   This creates the password-reset challenge table required by the email-code flow.

5. Start the development server:

   ```powershell
   python manage.py runserver
   ```

Visitors can create accounts at `/accounts/register/`. New accounts remain inactive until the address owner verifies the six-digit code sent to their email. Verification codes are hashed in the database, expire after 10 minutes, allow five verification attempts, and are limited to three sends per account per hour (with a 60-second resend cooldown). Existing active accounts are marked verified by the email-verification migration.

Users can request a password reset from the login page. Reset codes are sent only to the verified account's registered address, expire after 10 minutes, allow five verification attempts, and are limited to three sends per account per hour (with a 60-second resend cooldown). Responses do not reveal whether an email is registered. The `.env` file is excluded from Git; do not commit real credentials.

Settings are loaded from `.env` and can also be supplied as process environment variables. Registration verification settings are `REGISTRATION_OTP_TIMEOUT`, `REGISTRATION_OTP_MAX_ATTEMPTS`, `REGISTRATION_OTP_MAX_REQUESTS`, `REGISTRATION_OTP_RATE_WINDOW`, and `REGISTRATION_OTP_RESEND_COOLDOWN`. The corresponding `PASSWORD_RESET_*` settings control reset codes. Timeouts must be between five and ten minutes.
Authenticated sessions expire 30 minutes after login. Set `LOGIN_SESSION_MAX_AGE` (in seconds) to change the maximum login duration. Public blog pages remain accessible without signing in.

## Content workflows

- Authors can create drafts, publish immediately, or schedule a post with a future publication time.
- Authors can manage their posts from `/blog/manage/`, where they can edit or delete their own posts. Deletion requires confirmation; authors cannot modify other users' posts.
- Scheduled posts remain private until the publishing command runs. Run it periodically (for example, once per minute via Task Scheduler):

  ```powershell
  python manage.py publish_scheduled_posts
  python manage.py send_post_notifications
  ```

- Subscription requests remain inactive until the address owner confirms the emailed link. Resubscribing requires confirmation again.
- `send_post_notifications` records delivery attempts per subscriber and post. Successful recipients are not emailed again when a failed delivery is retried.
- Comment submissions remain pending until approved by staff in Django admin or the moderation queue.
- RSS: `/feed/rss/`; sitemap: `/sitemap.xml`; admin: `/admin/`.

To test account creation, register with an email address you can access, enter the emailed six-digit verification code, then log in. To test password recovery, request a code from **Forgot your password?**, enter the emailed code, and submit a new password. Confirm it works on the login page. With the console email backend, copy each code from the runserver output instead.

## Checks

```powershell
python manage.py check
python manage.py test
```