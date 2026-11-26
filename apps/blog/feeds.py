from django.contrib.syndication.views import Feed
from django.utils.feedgenerator import Atom1Feed
from django.urls import reverse
from .models import Post


class LatestPostsFeed(Feed):
    title = "Personal Blog"
    link = "/blog/"
    description = "Latest published posts"

    def items(self):
        return Post.published.select_related("author")[:20]

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return item.excerpt or item.body

    def item_link(self, item):
        return reverse("post_detail", kwargs={"slug": item.slug})

    def item_author_name(self, item):
        return item.author.get_full_name() or item.author.username

    def item_pubdate(self, item):
        return item.published_at


class LatestPostsAtomFeed(LatestPostsFeed):
    feed_type = Atom1Feed
    subtitle = LatestPostsFeed.description
