import hmac

import bcrypt
from .hasher import HasherInterface


class BcryptHasher(HasherInterface):
    def __init__(self, rounds=None, prefix=None):
        if rounds is None:
            rounds = 12
        if prefix is None:
            prefix = "2b"
        self._rounds = rounds
        self._prefix = prefix

    def hash(self, password: str) -> str:
        """
        Hashes a password using bcrypt with random salt
        :param password: clear password to hash
        :return: hash string
        """
        if len(password) == 0:
            raise ValueError("hash(): empty password")

        password = password.encode("utf-8")
        # bcrypt only uses the first 72 bytes; reject longer passwords explicitly
        # so they are never silently truncated (bcrypt <5 truncates, >=5 raises)
        if len(password) > 72:
            raise ValueError("hash(): password cannot be longer than 72 bytes")
        salt = bcrypt.gensalt(rounds=self._rounds, prefix=self._prefix.encode("utf-8"))

        return bcrypt.hashpw(password, salt).decode("utf-8")

    def is_valid(self, password: str, pw_hash: str) -> bool:
        """
        Compares a cleartext password with a password hash
        :param password: clear password
        :param pw_hash: hash to validate
        :return: True if the hash matches the supplied password; False if it doesn't, or if the hash is malformed
        """
        pw_hash = pw_hash.encode("utf-8")
        password = password.encode("utf-8")

        # passwords over 72 bytes cannot have produced a valid hash() output;
        # return False deterministically instead of truncating or raising
        if len(password) > 72:
            return False

        try:
            result = bcrypt.hashpw(password, pw_hash)
        except ValueError:
            # malformed hash, no password can match it
            return False
        return hmac.compare_digest(result, pw_hash)

    def need_rehash(self, pw_hash, prefix=None):
        """
        Check if the number of rounds on the supplied hash is enough, or if one should re-hash the password
        :param pw_hash: hash to verify
        :param prefix: optional prefix
        :return: True if hash number of rounds is below current object configuration
        """
        if prefix is None:
            prefix = self._prefix
        if len(pw_hash) < 4:
            raise ValueError("hash(): hash cannot be empty")
        tokens = pw_hash[1:].split("$", 2)
        if len(tokens) < 3 or tokens[0] != prefix or not tokens[1].isdigit():
            raise ValueError("hash(): invalid hash")

        return int(tokens[1]) < self._rounds
