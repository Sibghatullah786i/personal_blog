import bleach
from django.db import migrations


ALLOWED_TAGS = {
    "a", "blockquote", "br", "code", "em", "h2", "h3", "h4", "hr", "i",
    "li", "ol", "p", "pre", "s", "strong", "u", "ul", "img",
}
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title"],
    "img": ["src", "alt", "title", "width", "height"],
}


def sanitize_existing_bodies(apps, schema_editor):
    Post = apps.get_model("blog", "Post")
    database = schema_editor.connection.alias
    posts = Post.objects.using(database).only("pk", "body")

    for post in posts.iterator():
        sanitized_body = bleach.clean(
            post.body or "",
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRIBUTES,
            protocols={"http", "https", "mailto"},
            strip=True,
            strip_comments=True,
        )
        if sanitized_body != post.body:
            Post.objects.using(database).filter(pk=post.pk).update(body=sanitized_body)


class Migration(migrations.Migration):

    dependencies = [
        ("blog", "0003_postnotification"),
    ]

    operations = [
        migrations.RunPython(sanitize_existing_bodies, migrations.RunPython.noop),
    ]
