"""Business logic for accounts. Views stay thin and call these functions."""

from rest_framework_simplejwt.tokens import RefreshToken

from .models import User


def register_user(*, email: str, password: str, name: str = "") -> User:
    return User.objects.create_user(email=email, password=password, name=name)


def issue_tokens(user: User) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}
