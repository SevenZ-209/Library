from rest_framework.throttling import SimpleRateThrottle


class PasswordResetThrottle(SimpleRateThrottle):
    """Chặn việc gửi dồn dập email đặt lại mật khẩu từ cùng một địa chỉ IP."""
    scope = 'password_reset'
    rate = '5/hour'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}
