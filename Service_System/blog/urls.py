from django.urls import path, include
from rest_framework import routers
from . import api, views

router = routers.DefaultRouter()
router.register('Post', views.blogImage)

# Final project: 이미지 목록·획득 API
api_router = routers.DefaultRouter()
api_router.root_view_name = 'images-api-root'
api_router.register('images', api.ImageViewSet, basename='image')

urlpatterns = [
    path('', views.post_list, name='post_list'),
    path('post/<int:pk>/', views.post_detail, name='post_detail'),
    path('post/new/', views.post_new, name='post_new'),
    path('post/<int:pk>/edit/', views.post_edit, name='post_edit'),
    path('js_test/', views.js_test, name='js_test'),
    path('api_root/', include(router.urls)),
    path('api/me/', api.me, name='api_me'),
    path('api/', include(api_router.urls)),
]