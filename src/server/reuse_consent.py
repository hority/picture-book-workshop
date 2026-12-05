"""Optional guardian declarations. This is not identity verification or a public share grant."""
import csv
import hashlib
import hmac
import io
import json
import secrets
import zipfile
from datetime import datetime, timezone
from uuid import uuid4

from flask import abort, redirect, render_template, request, send_file, session, url_for
from flask_login import current_user, login_required
from server import db
from server.models import MagicQRCode, MagicUser, PictureBook, User
from server.models.reuse_consent import ConsentPdfExport, ReuseConsent

POLICY_VERSION = '2026-11-09.v1'
STATUS_LABELS = {'accepted': '同意あり（保護者の自己申告）', 'declined': '不同意・撤回', 'unknown': '未確認（利用不可）'}
POLICY_TEXT = '''【保護者（親権者等の法定代理人）の方へ】
対象は、この確認の後に、この作者が本イベントで新たに作成する絵本（文章・画像・PDF）です。過去に作成した作品は含みません。
ナインパーティー（IX-Party）および本イベントの主催団体が、本イベントと今後の絵本制作イベントの運営、活動紹介および実施報告のために、対象作品を無償で複製し、印刷物・報告資料に掲載し、公式WebサイトやSNSで公開することを許諾します。SNS等は不特定多数が閲覧でき、第三者による保存・再共有が生じる場合があります。
利用は上記目的に必要な範囲に限ります。著作権の譲渡ではなく、作品の販売、第三者への目的外利用の許諾、AI学習への利用は含みません。掲載に必要なサイズ・形式の調整以外の内容変更は別途確認します。本名・顔写真など個人を特定する情報の公開はこの同意に含まず、含まれる場合は除去するか別途確認します。
同意は任意です。同意しなくてもイベント参加・絵本作成・持ち帰りPDFの利用に不利益はありません。お子さまの意向も確認し、公表を望まない場合は同意しないでください。
イベント中は「保護者の作品利用設定」で変更できます。イベント終了後は主催者・イベント受付に作品番号を伝え、同意の撤回や掲載の停止を申し出てください。撤回後は新たな利用を停止し、管理可能な掲載物は削除等を行います。既に配布した印刷物や第三者の保存・再共有は回収できない場合があります。
記録するのは、作者・イベント・選択内容・確認文面と版・記録日時・法定代理人である旨の自己申告です。保護者の氏名・連絡先や本人確認書類は収集しません。この操作だけで保護者の本人確認が完了したとは扱いません。'''


def latest_consent(user_key, qr_key):
    return ReuseConsent.query.filter_by(user_key=user_key, qr_key=qr_key).order_by(ReuseConsent.key.desc()).first()


def after_login_url(user):
    link = MagicUser.query.filter_by(user_key=user.key).first()
    record = latest_consent(user.key, link.qr_key) if link else None
    endpoint = 'aibook.reuse_consent' if link and (record is None or record.decision == 'unknown'
                                                      or record.policy_version != POLICY_VERSION) else 'aibook.index'
    return url_for(endpoint)


def utc_iso(value):
    return value.replace(tzinfo=timezone.utc).isoformat() if value.tzinfo is None else value.astimezone(timezone.utc).isoformat()


def declaration_data(record):
    if record is None:
        return None
    return {'record_id': record.key, 'author_id': record.user_key, 'event_id': record.qr_key,
            'event_title': record.event_title, 'decision': record.decision,
            'policy_version': record.policy_version, 'policy_text': record.policy_text,
            'recorded_at': utc_iso(record.recorded_at),
            'guardian_attested': record.guardian_attested,
            'guardian_identity_verified': False, 'source': record.source,
            'recorded_by_user_id': record.recorded_by_user_key}


def book_consent_data(book):
    recorded = db.session.get(ReuseConsent, book.reuse_consent_key) if book.reuse_consent_key else None
    latest = latest_consent(book.user_key, book.event_key) if book.event_key else None
    matches = recorded and recorded.user_key == book.user_key and recorded.qr_key == book.event_key
    status = 'unknown'
    if matches:
        if recorded.decision == 'declined' or (latest and latest.decision == 'declined'):
            status = 'declined'
        elif (recorded.decision == 'accepted' and recorded.guardian_attested and latest
              and latest.decision == 'accepted' and latest.guardian_attested
              and latest.policy_version == recorded.policy_version
              and not ReuseConsent.query.filter(
                  ReuseConsent.user_key == book.user_key, ReuseConsent.qr_key == book.event_key,
                  ReuseConsent.key > recorded.key,
                  ReuseConsent.decision.in_(['declined', 'unknown'])).first()):
            status = 'accepted'
    return {'status': status, 'status_label': STATUS_LABELS[status],
            'creation_declaration': declaration_data(recorded) if matches else None,
            'latest_declaration': declaration_data(latest),
            'notice': '保護者の本人確認は未実施。利用前に最新状態と作品内の個人情報を確認してください。'}


def csrf_token(event_key=None):
    context = [current_user.key, event_key]
    if not session.get('reuse_csrf') or session.get('reuse_csrf_context') != context:
        session['reuse_csrf'] = secrets.token_urlsafe(32)
        session['reuse_csrf_context'] = context
    return session['reuse_csrf']


def check_csrf(event_key=None):
    token = session.get('reuse_csrf', '')
    submitted = request.form.get('csrf_token', '')
    if (not token or not hmac.compare_digest(token.encode(), submitted.encode())
            or session.get('reuse_csrf_context') != [current_user.key, event_key]):
        abort(400, '画面を開き直して、もう一度お試しください。')


def require_admin():
    if current_user.id != 'admin':
        abort(403)


def register_routes(blueprint):
    @blueprint.route('/reuse-consent', methods=['GET', 'POST'])
    @login_required
    def reuse_consent():
        from .views import active_magic_user
        link = active_magic_user(current_user)
        if link is None:
            abort(403)
        current = latest_consent(current_user.key, link.qr_key)
        error = None
        if request.method == 'POST':
            check_csrf(link.qr_key)
            decision = request.form.get('decision')
            if request.form.get('policy_version') != POLICY_VERSION:
                error = '確認文面が更新されました。もう一度内容をご確認ください。'
            elif decision not in STATUS_LABELS:
                error = '選択内容を確認してください。'
            elif decision == 'accepted' and request.form.get('guardian_attested') != 'yes':
                error = '同意する場合は、法定代理人であることとお子さまの意向をご確認ください。'
            else:
                # No browser-supplied author, event, text, timestamp or role is trusted.
                record = ReuseConsent(user_key=current_user.key, qr_key=link.qr_key,
                                      decision=decision, policy_version=POLICY_VERSION,
                                      policy_text=POLICY_TEXT, event_title=link.qr.title or '絵本制作イベント',
                                      guardian_attested=decision == 'accepted',
                                      source='participant_screen', recorded_by_user_key=current_user.key)
                db.session.add(record)
                db.session.commit()
                session.pop('reuse_csrf', None)
                session.pop('reuse_csrf_context', None)
                return redirect(url_for('aibook.index'), code=303)
        return render_template('reuse_consent.html', author=current_user.name,
                               event_title=link.qr.title or '絵本制作イベント', current=current,
                               labels=STATUS_LABELS, policy=POLICY_TEXT, version=POLICY_VERSION,
                               csrf_token=csrf_token(link.qr_key), error=error), 400 if error else 200

    @blueprint.route('/magicqr/consents')
    @login_required
    def consent_admin():
        require_admin()
        event_key = request.args.get('event', type=int)
        query = PictureBook.query
        if event_key is not None:
            # Legacy books may be linked to an event through their author, but
            # are still unknown. Never backfill an accepted declaration.
            user_keys = db.session.query(MagicUser.user_key).filter_by(qr_key=event_key)
            query = query.filter(db.or_(PictureBook.event_key == event_key,
                                       db.and_(PictureBook.event_key.is_(None), PictureBook.user_key.in_(user_keys))))
        books = query.order_by(PictureBook.created_at.desc()).all()
        rows = [{'book': book, 'consent': book_consent_data(book)} for book in books]
        declarations = ReuseConsent.query
        if event_key is not None:
            declarations = declarations.filter_by(qr_key=event_key)
        exports = ConsentPdfExport.query.filter(ConsentPdfExport.book_key.in_([book.key for book in books])).order_by(ConsentPdfExport.recorded_at.desc()).all()
        return render_template('consent_admin.html', rows=rows, exports=exports,
                               declarations=declarations.order_by(ReuseConsent.key.desc()).all(),
                               authors={user.key: user.name for user in User.query.all()},
                               events=MagicQRCode.query.all(), selected_event=event_key,
                               labels=STATUS_LABELS, csrf_token=csrf_token())

    @blueprint.route('/magicqr/consents/<int:key>/pdf.zip', methods=['POST'])
    @login_required
    def consent_pdf_export(key):
        require_admin()
        check_csrf()
        book = db.session.get(PictureBook, key)
        if book is None:
            abort(404)
        from .print_service import export_pdf_portrait
        response = export_pdf_portrait(key)
        response.direct_passthrough = False
        try:
            pdf = response.get_data()
        finally:
            response.close()
        export_id = str(uuid4())
        filename = f'book-{key}.pdf'
        digest = hashlib.sha256(pdf).hexdigest()
        data = {'export_id': export_id, 'book_id': key, 'book_title': book.title,
                'author_id': book.user_key, 'event_id': book.event_key,
                'pdf_filename': filename, 'pdf_sha256': digest,
                'exported_at': datetime.now(timezone.utc).isoformat(),
                'consent': book_consent_data(book)}
        manifest = json.dumps(data, ensure_ascii=False, indent=2)
        db.session.add(ConsentPdfExport(key=export_id, book_key=key,
                                       manifest_json=manifest, pdf_sha256=digest))
        db.session.commit()
        output = io.BytesIO()
        csv_file = io.StringIO()
        writer = csv.writer(csv_file)
        writer.writerow(['export_id', 'book_id', 'author_id', 'event_id', 'pdf_filename', 'pdf_sha256', 'status', 'exported_at'])
        writer.writerow([export_id, key, book.user_key, book.event_key or '', filename, digest,
                         data['consent']['status'], data['exported_at']])
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(filename, pdf)
            archive.writestr('consent.json', manifest)
            archive.writestr('consent.csv', csv_file.getvalue().encode('utf-8-sig'))
            archive.writestr('README.txt', 'PDFとconsent.json・consent.csvをセットで保管してください。\n'
                             '書き出し時点の記録であり、永続的な利用許可証ではありません。\n'
                             '利用前に管理画面で最新の同意・撤回状況と作品内の個人情報を確認してください。\n'
                             '未確認・不同意の作品は二次利用できません。持ち帰りPDFの共有権限とは別の記録です。\n')
        output.seek(0)
        return send_file(output, mimetype='application/zip', as_attachment=True,
                         download_name=f'book-{key}-consent-{export_id}.zip')

    @blueprint.route('/magicqr/consents/<int:key>/withdraw', methods=['POST'])
    @login_required
    def consent_withdraw(key):
        require_admin()
        check_csrf()
        record = db.session.get(ReuseConsent, key)
        if record is None:
            abort(404)
        db.session.add(ReuseConsent(user_key=record.user_key, qr_key=record.qr_key,
                                   decision='declined', policy_version=record.policy_version,
                                   policy_text=record.policy_text, event_title=record.event_title,
                                   guardian_attested=False, source='admin_withdrawal',
                                   recorded_by_user_key=current_user.key))
        db.session.commit()
        return redirect(url_for('aibook.consent_admin', event=record.qr_key), code=303)

    @blueprint.route('/magicqr/consents/exports/<export_id>.json')
    @login_required
    def consent_export_record(export_id):
        require_admin()
        record = db.session.get(ConsentPdfExport, export_id)
        if record is None:
            abort(404)
        return send_file(io.BytesIO(record.manifest_json.encode('utf-8')),
                         mimetype='application/json', as_attachment=True,
                         download_name=f'consent-{record.key}.json')
