from django.contrib import admin
from django.utils.html import format_html

from .models import Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('id', 'thumbnail', 'title', 'author', 'label', 'count', 'source', 'created_date')
    list_display_links = ('id', 'title')
    list_filter = ('label', 'source', 'created_date')
    search_fields = ('title', 'text')
    date_hierarchy = 'created_date'
    ordering = ('-created_date',)

    @admin.display(description='image')
    def thumbnail(self, obj):
        if not obj.image:
            return '-'
        return format_html('<img src="{}" style="height:48px;border-radius:4px">', obj.image.url)
