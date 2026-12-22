from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from threading import Lock
import time

from PIL import Image
import pypdfium2 as pdfium
import pytest
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.pdfencrypt import StandardEncryption

from clausewise.pdf_adapter import (
    Limits, PreparationError, prepare_pdf, prepare_png, verify_quote, check_image_budget,
)


@pytest.fixture
def root(tmp_path):
    return tmp_path


def pdf(path, pages=("Policy quote on first page.",), password=None):
    c = canvas.Canvas(str(path), pagesize=(500, 700), encrypt=StandardEncryption(password) if password else None)
    for text in pages:
        c.drawString(40, 640, text)
        c.showPage()
    c.save()
    return path


def scan(path, count=8):
    c = canvas.Canvas(str(path), pagesize=(500, 700))
    for index in range(count):
        with Image.new('RGB', (400, 600), (245-index, 245, 245)) as im:
            c.drawImage(ImageReader(im), 20, 20, 460, 660)
        c.showPage()
    c.save()
    return path


def png(path):
    with Image.new('RGB', (1200, 800), 'white') as image:
        image.save(path)
    return path


def test_page_text_and_source_integrity(root):
    prepared = prepare_pdf(pdf(root/'source.pdf', ('Exact quote here.', 'Different second page.')), root, 'SRC-1')
    assert len(prepared.pages) == 2
    assert prepared.source.filename == 'source.pdf'
    assert len(prepared.source.sha256) == 64
    assert prepared.extractor.startswith('pdfium:')
    assert verify_quote(prepared, 'SRC-1', 1, 'Exact   quote\nhere.')
    assert not verify_quote(prepared, 'SRC-1', 2, 'Exact quote here.')
    assert not verify_quote(prepared, 'WRONG', 1, 'Exact quote here.')
    assert not verify_quote(prepared, 'SRC-1', 1, 'exact quote here.')
    assert not verify_quote(prepared, 'SRC-1', 1, 'Exact quotation here.')
    assert not verify_quote(prepared, 'SRC-1', 1, '')
    assert not verify_quote(prepared, 'SRC-1', True, 'Exact quote here.')
    assert str(root) not in repr(prepared)


@pytest.mark.parametrize('page', [0, -1, 3, 1.5, '1', None])
def test_invalid_page_cannot_match(root, page):
    prepared = prepare_pdf(pdf(root/'a.pdf'), root, 'A')
    assert not verify_quote(prepared, 'A', page, 'Policy')


def test_eight_scan_pages_have_individual_bounded_images_and_no_ocr(root):
    prepared = prepare_pdf(scan(root/'scan.pdf'), root, 'SCAN')
    assert [p.page_number for p in prepared.pages] == list(range(1, 9))
    assert all(not p.text.strip() for p in prepared.pages)
    for p in prepared.pages:
        assert p.image.page_number == p.page_number
        assert p.image.source == prepared.source
        assert p.image.interpretation == 'not_interpreted'
        assert max(p.image.width, p.image.height) <= 1800
        assert len(p.image.png) <= 2*1024*1024
        assert p.warnings
        with Image.open(BytesIO(p.image.png)) as im:
            assert im.size == (p.image.width, p.image.height)
            assert abs(im.width/im.height-500/700) < .01
        assert not verify_quote(prepared, 'SCAN', p.page_number, 'made-up OCR')
    check_image_budget(tuple(p.image for p in prepared.pages))


def test_blank_page_is_not_claimed_interpreted_scan(root):
    prepared = prepare_pdf(pdf(root/'blank.pdf', ('',)), root, 'B')
    assert prepared.pages[0].image
    assert 'not necessarily a scan' in prepared.pages[0].warnings[0]


def test_text_pdf_embedded_image_limitation(root):
    path=root/'mixed.pdf'
    c=canvas.Canvas(str(path));c.drawString(30,700,'Available text')
    with Image.new('RGB',(40,40),'red') as im:c.drawImage(ImageReader(im),50,50)
    c.save()
    p=prepare_pdf(path,root,'M').pages[0]
    assert p.text and p.image_objects == 1
    assert p.image is None and 'embedded image content' in p.warnings[0]


@pytest.mark.parametrize('kind', ['missing','empty','corrupt','encrypted'])
def test_bad_sources_fail_without_complete_result(root, kind):
    path=root/'bad.pdf'
    if kind=='empty':path.write_bytes(b'')
    if kind=='corrupt':path.write_bytes(b'not a PDF')
    if kind=='encrypted':pdf(path,password='test-only-password')
    with pytest.raises(PreparationError) as error:prepare_pdf(path,root,'BAD')
    assert str(root) not in str(error.value)


def test_source_path_and_symlink_escape(root, tmp_path_factory):
    outside=tmp_path_factory.mktemp('outside')/'secret.pdf';pdf(outside)
    with pytest.raises(PreparationError):prepare_pdf(outside,root,'X')
    (root/'escape.pdf').symlink_to(outside)
    with pytest.raises(PreparationError):prepare_pdf(root/'escape.pdf',root,'X')


@pytest.mark.parametrize('limits', [Limits(max_pages=1), Limits(max_source_bytes=10)])
def test_pdf_page_and_size_bounds(root, limits):
    path=pdf(root/'a.pdf', ('first','second'))
    with pytest.raises(PreparationError):prepare_pdf(path,root,'A',limits)


def test_scanned_page_and_combined_payload_bounds(root):
    path=scan(root/'a.pdf',2)
    with pytest.raises(PreparationError):prepare_pdf(path,root,'A',Limits(max_image_pages=1))
    with pytest.raises(PreparationError):prepare_pdf(path,root,'A',Limits(max_base64_bytes=100))
    one=prepare_png(png(root/'one.png'),root,'ONE')
    limit=Limits(max_base64_bytes=one.base64_bytes+1)
    check_image_budget((one,),limit)
    with pytest.raises(PreparationError):check_image_budget((one,one),limit)


def test_multiple_png_sources_preserve_ids_without_interpretation(root):
    images=tuple(prepare_png(png(root/f'{n}.png'),root,f'P-{n}') for n in range(3))
    check_image_budget(images)
    assert len({i.source.document_id for i in images}) == 3
    assert all(i.page_number is None and i.interpretation=='not_interpreted' for i in images)


@pytest.mark.parametrize('bad', [b'',b'jpeg bytes',b'\x89PNG\r\n\x1a\ncorrupt'])
def test_png_validation_failures(root,bad):
    path=root/'bad.png';path.write_bytes(bad)
    with pytest.raises(PreparationError):prepare_png(path,root,'BAD')


def test_png_dimensions_and_byte_limits(root):
    path=png(root/'large.png')
    with pytest.raises(PreparationError):prepare_png(path,root,'P',Limits(max_source_pixels=10))
    with pytest.raises(PreparationError):prepare_png(path,root,'P',Limits(max_source_image_bytes=10))
    with pytest.raises(PreparationError):prepare_png(path,root,'P',Limits(max_png_bytes=1))


def test_all_pdfium_calls_are_serialised_for_parallel_requests(root, monkeypatch):
    path=pdf(root/'a.pdf');original=pdfium.PdfTextPage.get_text_bounded
    active=peak=0;guard=Lock()
    def observed(self,*args,**kwargs):
        nonlocal active,peak
        with guard:active+=1;peak=max(peak,active)
        try:time.sleep(.003);return original(self,*args,**kwargs)
        finally:
            with guard:active-=1
    monkeypatch.setattr(pdfium.PdfTextPage,'get_text_bounded',observed)
    with ThreadPoolExecutor(max_workers=4) as pool:
        out=list(pool.map(lambda n:prepare_pdf(path,root,f'P-{n}'),range(16)))
    assert peak==1 and len(out)==16


def test_failure_closes_resources_and_releases_lock(root,monkeypatch):
    path=pdf(root/'a.pdf');docs=[];pages=[]
    original_doc=pdfium.PdfDocument.__enter__;original_page=pdfium.PdfDocument.get_page
    def capture_doc(self):docs.append(self);return original_doc(self)
    def capture_page(self,*args,**kwargs):
        page=original_page(self,*args,**kwargs);pages.append(page);return page
    monkeypatch.setattr(pdfium.PdfDocument,'__enter__',capture_doc)
    monkeypatch.setattr(pdfium.PdfDocument,'get_page',capture_page)
    with monkeypatch.context() as patch:
        def fail(*args,**kwargs):raise RuntimeError('test extraction failure')
        patch.setattr(pdfium.PdfPage,'get_textpage',fail)
        with pytest.raises(PreparationError):prepare_pdf(path,root,'A')
    assert docs and pages and all(x.raw is None for x in docs+pages)
    assert prepare_pdf(path,root,'B').pages[0].text


def test_render_failure_is_blocking_and_safe_to_retry(root,monkeypatch):
    path=scan(root/'scan.pdf',1)
    with monkeypatch.context() as patch:
        def fail(*args,**kwargs):raise RuntimeError('test rendering failure')
        patch.setattr(pdfium.PdfPage,'render',fail)
        with pytest.raises(PreparationError):prepare_pdf(path,root,'SCAN')
    assert prepare_pdf(path,root,'SCAN').pages[0].image


def test_invalid_configuration_rejected():
    with pytest.raises(ValueError):Limits(max_edge=0)


def test_render_preserves_orientation_and_corner_content(root):
    path=root/'markers.pdf';c=canvas.Canvas(str(path),pagesize=(500,700))
    c.setFillColorRGB(0,0,0);c.rect(0,600,100,100,fill=1,stroke=0)
    c.setFillColorRGB(.5,.5,.5);c.rect(400,0,100,100,fill=1,stroke=0)
    c.showPage();c.save()
    p=prepare_pdf(path,root,'MARKERS').pages[0].image
    with Image.open(BytesIO(p.png)) as im:
        assert im.getpixel((20,20))<20
        assert 90<im.getpixel((im.width-20,im.height-20))<170
        assert im.getpixel((im.width-20,20))>240


def test_missing_source_directory_is_a_safe_preparation_error(root):
    with pytest.raises(PreparationError):
        prepare_pdf(root/'missing.pdf',root/'no-directory','MISSING')


def test_invalid_source_identifier_and_format(root):
    path=pdf(root/'a.pdf')
    with pytest.raises(PreparationError):prepare_pdf(path,root,'../../wrong')
    with pytest.raises(PreparationError):prepare_png(path,root,'PNG')
