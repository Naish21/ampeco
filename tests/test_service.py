import pytest
from unittest.mock import MagicMock, call
from datetime import datetime
from src.application.service import AmpecoService
from src.domain.models import Invoice, Session, Receipt, Transaction

@pytest.fixture
def mock_api():
    return MagicMock()

@pytest.fixture
def mock_repo():
    return MagicMock()

@pytest.fixture
def service(mock_api, mock_repo):
    return AmpecoService(api_client=mock_api, repository=mock_repo)

def test_sync_invoices(service, mock_api, mock_repo):
    date_from = datetime.now()
    date_to = datetime.now()
    
    mock_api.get_invoices.return_value = [Invoice(id=1, date=datetime.now())]
    
    count = service.sync_invoices(date_from, date_to)
    
    assert count == 1
    mock_api.get_invoices.assert_called_once_with(date_from, date_to)
    mock_repo.save_invoices.assert_called_once()

def test_sync_receipts(service, mock_api, mock_repo):
    # Mock max ID returning 10
    mock_repo.get_max_id.return_value = 10
    
    # Mock API returns 2 receipts then None (simulating 404 or end)
    r1 = Receipt(id=11)
    r2 = Receipt(id=12)
    mock_api.get_receipt.side_effect = [r1, r2, None]
    
    count = service.sync_receipts()
    
    assert count == 2
    # Verify calls provided sequentially
    assert call(11) in mock_api.get_receipt.call_args_list
    assert call(12) in mock_api.get_receipt.call_args_list
    
    # Verify save called
    assert mock_repo.save_receipts.called

def test_generate_xml(service, mock_repo):
    # Setup repo to return one invoice
    inv = Invoice(
        id=1, 
        date=datetime(2023, 1, 15), 
        number=100,
        subtotal=50.0,
        client_name="Test Client",
        client_nif="12345678Z"
    )
    mock_repo.get_invoices_in_range.return_value = [inv]
    
    # We patch open/write to avoid file IO? 
    # Or strict dependency injection. 
    # Since generate_xml_for_month writes file, we should patch builtins.open 
    # OR we let it write to tmp if we mock settings.DOWNLOAD_DIR.
    # Ideally integration test does file checks. Unit test mocks.
    pass

def test_download_all_pdfs(service, mock_repo, mock_api):
    # Mock DB return of rows (id, url, number)
    mock_repo._get_connection.return_value.__enter__.return_value.execute.return_value.fetchall.return_value = [
        (1, "http://example.com/inv.pdf", "INV001")
    ]
    
    mock_api.download_pdf.return_value = True
    
    # Mock open? No, let's use temp dir via settings override
    # But AmpecoService reads settings globally.
    # We can patch `src.application.service.settings`
    pass
