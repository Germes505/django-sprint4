from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.constants import POSTS_BY_PAGE
from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post

User = get_user_model()


def get_posts_for_list(posts):
    """Публикации, доступные всем посетителям."""
    return posts.select_related(
        'author', 'category', 'location'
    ).filter(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True,
    )


def get_posts_with_comment_count(posts):
    """Дополняет набор постов количеством комментариев и сортирует его.

    После annotate() сортировка из Meta.ordering больше не применяется
    автоматически, поэтому задаём её явно, беря значение из модели.
    """
    return posts.annotate(
        comment_count=Count('comments')
    ).order_by(*Post._meta.ordering)


def _paginate(request, post_list):
    paginator = Paginator(post_list, POSTS_BY_PAGE)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    post_list = get_posts_with_comment_count(
        get_posts_for_list(Post.objects)
    )
    page_obj = _paginate(request, post_list)
    return render(request, 'blog/index.html', {'page_obj': page_obj})


def post_detail(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('author', 'category', 'location'),
        id=post_id,
    )
    # Отложенный, снятый с публикации или принадлежащий снятой категории
    # пост доступен только автору.
    if not (
        post.is_published
        and post.pub_date <= timezone.now()
        and post.category.is_published
    ) and (not request.user.is_authenticated or post.author != request.user):
        raise Http404('Пост не найден.')
    comments = post.comments.all()
    form = CommentForm()
    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': comments,
        'form': form,
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    post_list = get_posts_with_comment_count(
        get_posts_for_list(category.posts)
    )
    page_obj = _paginate(request, post_list)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': page_obj,
    })


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    post_list = get_posts_with_comment_count(
        profile_user.posts.select_related(
            'author', 'category', 'location'
        )
    )
    page_obj = _paginate(request, post_list)
    return render(request, 'blog/profile.html', {
        'profile': profile_user,
        'page_obj': page_obj,
    })


@login_required
def create_post(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


def _get_form_for_author(request, post_id):
    post = get_object_or_404(
        Post.objects.select_related('author', 'category', 'location'),
        id=post_id,
    )
    if post.author != request.user:
        return None, redirect('blog:post_detail', post_id=post.id)
    return post, None


@login_required
def edit_post(request, post_id):
    post, redir = _get_form_for_author(request, post_id)
    if redir:
        return redir
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post, redir = _get_form_for_author(request, post_id)
    if redir:
        return redir
    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')
    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


def _get_post_for_comment(request, post_id):
    """Страница комментирования поста доступна только по опубликованному
    посту (как и его страница), но при этом редактировать комментарии
    может только их автор.
    """
    return get_object_or_404(
        Post.objects.select_related('author', 'category', 'location'),
        id=post_id,
    )


@login_required
@require_POST
def add_comment(request, post_id):
    post = _get_post_for_comment(request, post_id)
    form = CommentForm(request.POST or None)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
    return redirect('blog:post_detail', post_id=post.id)


@login_required
def edit_comment(request, post_id, comment_id):
    post = get_object_or_404(Post, id=post_id)
    comment = get_object_or_404(Comment, id=comment_id, post=post)
    if comment.author != request.user:
        return redirect('blog:post_detail', post_id=post.id)
    form = CommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    post = get_object_or_404(Post, id=post_id)
    comment = get_object_or_404(Comment, id=comment_id, post=post)
    if comment.author != request.user:
        return redirect('blog:post_detail', post_id=post.id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post.id)
    return render(request, 'blog/comment.html', {'comment': comment})


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


def registration(request):
    form = UserCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:index')
    return render(
        request,
        'registration/registration_form.html',
        {'form': form},
    )
