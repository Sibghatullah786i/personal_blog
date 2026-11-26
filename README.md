# Fieldnotes — Django personal blog CMS

A server-rendered blog and lightweight CMS built with Django templates and forms. It includes author profiles, rich-text posts, draft/publish/schedule states, categories and tags, moderated comments, email subscriptions, RSS, sitemap, and per-session visitor counting.

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Configure local environment values by copying the example and setting a private `DJANGO_SECRET_KEY`:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set a unique secret before deployment and set `DJANGO_DEBUG=0`. The local email backend prints messages—including password reset links—to the development server console.

4. Apply database migrations and create an admin account:

   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

5. Start the development server:

   ```powershell
   python manage.py runserver
   ```

Visitors can create accounts at `/accounts/register/` and request a password reset from the login page. Password reset requires an email address on the account and a working email backend. The `.env` file is excluded from Git; do not commit real credentials.

Settings are loaded from `.env` and can also be supplied as process environment variables. Configure a production email backend and persistent database before deployment.

## Content workflows

- Authors can create drafts, publish immediately, or schedule a post with a future publication time.
- Authors can manage their posts from `/blog/manage/`, where they can edit or delete their own posts. Deletion requires confirmation; authors cannot modify other users' posts.
- Scheduled posts remain private until the publishing command runs. Run it periodically (for example, once per minute via Task Scheduler):

  ```powershell
  python manage.py publish_scheduled_posts
  ```

- New-post emails are sent to active subscribers when a post becomes public. Comment submissions remain pending until approved by staff in Django admin or the moderation queue.
- RSS: `/feed/rss/`; sitemap: `/sitemap.xml`; admin: `/admin/`.

## Checks

```powershell
python manage.py check
python manage.py test
```