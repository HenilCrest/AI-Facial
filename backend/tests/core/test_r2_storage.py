"""Unit tests for the Cloudflare R2 storage backend (Open Item #3).

R2 exposes an S3-compatible API via `boto3`, so these tests mock the
`boto3.client` the backend constructs rather than hitting a real R2
account/network — matching `CODING_STANDARDS.md` §15's "external calls
must always be tested via mocks/fakes, never live calls."
"""

from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError

from app.core.storage.r2_storage import R2Storage


@pytest.fixture()
def mock_client() -> MagicMock:
    return MagicMock()


@pytest.fixture()
def storage(mock_client: MagicMock) -> R2Storage:
    with patch("app.core.storage.r2_storage.boto3.client", return_value=mock_client):
        return R2Storage(
            account_id="acc123",
            access_key_id="key",
            secret_access_key="secret",
            bucket_name="my-bucket",
        )


def test_constructs_client_against_the_r2_endpoint(mock_client: MagicMock) -> None:
    with patch("app.core.storage.r2_storage.boto3.client", return_value=mock_client) as client_fn:
        R2Storage(
            account_id="acc123",
            access_key_id="key",
            secret_access_key="secret",
            bucket_name="my-bucket",
        )

    _, kwargs = client_fn.call_args
    assert kwargs["endpoint_url"] == "https://acc123.r2.cloudflarestorage.com"
    assert kwargs["aws_access_key_id"] == "key"
    assert kwargs["aws_secret_access_key"] == "secret"


def test_save_puts_the_object_and_returns_the_key(
    storage: R2Storage, mock_client: MagicMock
) -> None:
    reference = storage.save("images/user/token.jpg", b"bytes")

    mock_client.put_object.assert_called_once_with(
        Bucket="my-bucket", Key="images/user/token.jpg", Body=b"bytes"
    )
    assert reference == "images/user/token.jpg"


def test_read_returns_the_object_body(storage: R2Storage, mock_client: MagicMock) -> None:
    mock_client.get_object.return_value = {"Body": MagicMock(read=lambda: b"file-bytes")}

    result = storage.read("images/user/token.jpg")

    mock_client.get_object.assert_called_once_with(Bucket="my-bucket", Key="images/user/token.jpg")
    assert result == b"file-bytes"


def test_get_url_returns_a_presigned_url_not_a_public_one(
    storage: R2Storage, mock_client: MagicMock
) -> None:
    mock_client.generate_presigned_url.return_value = "https://presigned.example/signed"

    url = storage.get_url("images/user/token.jpg")

    mock_client.generate_presigned_url.assert_called_once_with(
        "get_object",
        Params={"Bucket": "my-bucket", "Key": "images/user/token.jpg"},
        ExpiresIn=3600,
    )
    assert url == "https://presigned.example/signed"


def test_delete_deletes_the_object(storage: R2Storage, mock_client: MagicMock) -> None:
    storage.delete("images/user/token.jpg")

    mock_client.delete_object.assert_called_once_with(
        Bucket="my-bucket", Key="images/user/token.jpg"
    )


def test_exists_returns_true_when_head_object_succeeds(
    storage: R2Storage, mock_client: MagicMock
) -> None:
    mock_client.head_object.return_value = {}

    assert storage.exists("images/user/token.jpg") is True


def test_exists_returns_false_on_a_404(storage: R2Storage, mock_client: MagicMock) -> None:
    mock_client.head_object.side_effect = ClientError(
        {"Error": {"Code": "404", "Message": "Not Found"}}, "HeadObject"
    )

    assert storage.exists("missing.jpg") is False


def test_exists_reraises_unexpected_client_errors(
    storage: R2Storage, mock_client: MagicMock
) -> None:
    mock_client.head_object.side_effect = ClientError(
        {"Error": {"Code": "403", "Message": "Forbidden"}}, "HeadObject"
    )

    with pytest.raises(ClientError):
        storage.exists("images/user/token.jpg")
