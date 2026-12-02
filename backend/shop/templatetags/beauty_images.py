from django import template
from django.templatetags.static import static
from django.utils.text import slugify
register = template.Library()
@register.filter
def collection_photo(category):
    key = slugify(str(category))
    if key not in {'face-care','serums','moisturizers','body-care','hair-care','gift-sets'}:
        key = 'collection'
    return static(f'shop/images/{key}.webp')
