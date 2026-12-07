from django.contrib.auth.models import User
from rest_framework import serializers

from blog.models import Post


class PostSerializer(serializers.HyperlinkedModelSerializer):
    """/api_root/Post/ (ch05·ch08 호환). 응답은 JSON 배열, image 는 절대 URL.

    author 를 보내지 않으면 토큰으로 인증된 사용자가 작성자가 된다 (views.blogImage.perform_create).
    label/count/confidence/source 는 Edge 가 보내는 선택 필드 (안 보내도 됨).
    """
    author = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False)

    class Meta:
        model = Post
        fields = ('id', 'author', 'title', 'text', 'created_date', 'published_date', 'image',
                  'label', 'count', 'confidence', 'source')


class ImageSerializer(serializers.ModelSerializer):
    """/api/images/ 목록·단건 조회용 (읽기 전용)."""
    author = serializers.CharField(source='author.username', read_only=True)
    image = serializers.SerializerMethodField()
    image_file_url = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = ('id', 'author', 'title', 'text', 'created_date', 'published_date',
                  'image', 'image_file_url', 'label', 'count', 'confidence', 'source')
        read_only_fields = fields

    def _abs(self, path):
        request = self.context.get('request')
        return request.build_absolute_uri(path) if request else path

    def get_image(self, obj):
        return self._abs(obj.image.url) if obj.image else None

    def get_image_file_url(self, obj):
        """인증이 필요한 이미지 획득 API 주소 (/api/images/<id>/image/)."""
        return self._abs(f'/api/images/{obj.pk}/image/')
