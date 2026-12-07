from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from rest_framework import permissions, viewsets

from .forms import PostForm
from .models import Post
from .permissions import CanWritePost, can_change_post, is_readonly_user
from django.core.exceptions import PermissionDenied
from .serializers import PostSerializer


def post_list(request):
    posts = Post.objects.filter(
        published_date__lte=timezone.now()
    ).order_by('published_date')
    return render(request, 'blog/post_list.html', {'posts': posts})


def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    return render(request, 'blog/post_detail.html', {'post': post})


@login_required
def post_new(request):
    if is_readonly_user(request.user):
        raise PermissionDenied('조회용 계정은 게시글을 작성할 수 없습니다.')
    if request.method == "POST":
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.published_date = timezone.now()
            post.save()
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm()
    return render(request, 'blog/post_edit.html', {'form': form})


@login_required
def post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if not can_change_post(request.user, post):
        raise PermissionDenied('글쓴이 본인 또는 관리자만 수정할 수 있습니다.')
    if request.method == "POST":
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.published_date = timezone.now()
            post.save()
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm(instance=post)
    return render(request, 'blog/post_edit.html', {'form': form})


def js_test(request):
    return render(request, 'blog/js_test.html', {})


class blogImage(viewsets.ModelViewSet):
    """RESTful API: /api_root/Post/ (GET 목록 조회, POST 새 게시글 작성)"""
    queryset = Post.objects.all().order_by('-created_date')
    serializer_class = PostSerializer
    # 조회는 누구나, 작성은 토큰 인증 필요(조회용 계정 제외), 수정/삭제는 글쓴이 또는 관리자
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, CanWritePost]

    def perform_create(self, serializer):
        if 'author' in serializer.validated_data:
            serializer.save()
        else:
            serializer.save(author=self.request.user)
