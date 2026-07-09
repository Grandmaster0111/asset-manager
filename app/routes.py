import csv
import uuid
from io import StringIO, BytesIO
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, session, jsonify

from app import db, csrf
from app.models import Asset, Category, Transaction
from app.auth import check_auth, require_auth

main = Blueprint('main', __name__)

@main.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        session.clear()
        if check_auth(username, password):
            session['user'] = username
            flash('Logged in successfully.', 'success')
            return redirect(url_for('main.index'))
        else:
            flash('Invalid credentials.', 'danger')
    return render_template('login.html')

@main.route('/logout')
def logout():
    session.clear()
    flash('For security, you have been fully logged out.', 'info')
    return redirect(url_for('main.login'))

@main.route('/')
@require_auth
def index():
    f = request.args.get('filter', 'total')
    cat_id = request.args.get('category', 'all')
    group_by = request.args.get('group', 'none')

    query = Asset.query
    if f == 'available': query = query.filter_by(status='Available')
    elif f == 'borrowed': query = query.filter_by(status='Borrowed')

    if cat_id != 'all':
        query = query.filter_by(category_id=int(cat_id))

    assets = query.order_by(Asset.name.asc()).all()
    categories = Category.query.all()

    grouped_assets = None
    if group_by != 'none':
        from itertools import groupby
        if group_by == 'category':
            key_func = lambda x: x.category.name if x.category else 'General'
        elif group_by == 'status':
            key_func = lambda x: x.status
        elif group_by == 'owner':
            key_func = lambda x: x.owner
        
        assets.sort(key=key_func)
        grouped_assets = [(k, list(g)) for k, g in groupby(assets, key=key_func)]

    return render_template('index.html', assets=assets, grouped_assets=grouped_assets, 
                           categories=categories, current_filter=f, 
                           current_category=cat_id, current_group=group_by)

@main.route('/api/live_inventory')
@require_auth
def live_inventory():
    f = request.args.get('filter', 'total')
    cat_id = request.args.get('category', 'all')
    group_by = request.args.get('group', 'none')

    query = Asset.query
    if f == 'available': query = query.filter_by(status='Available')
    elif f == 'borrowed': query = query.filter_by(status='Borrowed')

    if cat_id != 'all':
        query = query.filter_by(category_id=int(cat_id))

    assets = query.order_by(Asset.name.asc()).all()

    grouped_assets = None
    if group_by != 'none':
        from itertools import groupby
        if group_by == 'category':
            key_func = lambda x: x.category.name if x.category else 'General'
        elif group_by == 'status':
            key_func = lambda x: x.status
        elif group_by == 'owner':
            key_func = lambda x: x.owner
        
        assets.sort(key=key_func)
        grouped_assets = [(k, list(g)) for k, g in groupby(assets, key=key_func)]

    return render_template('partials/asset_tables.html', assets=assets, grouped_assets=grouped_assets)

@main.route('/add', methods=['POST'])
@require_auth
def add_asset():
    # 1. Bulk CSV Import
    if 'csv_file' in request.files and request.files['csv_file'].filename:
        if not session.get('is_admin'):
            flash('Unauthorized Action. Admins only.', 'danger')
            return redirect(url_for('main.index'))
            
        file = request.files['csv_file']
        if file.filename.endswith('.csv'):
            stream = StringIO(file.stream.read().decode("UTF8"), newline=None)
            csv_input = csv.DictReader(stream)
            count = 0
            for row in csv_input:
                unique_id = row.get('Asset ID') or row.get('Unique ID') or row.get('unique_id')
                name = row.get('Name') or row.get('Asset Name')
                owner = row.get('Owner') or row.get('Department')
                cat_name = row.get('Category')
                
                if not name or not owner or not cat_name or not unique_id: continue
                
                cat = Category.query.filter_by(name=cat_name).first()
                if not cat:
                    cat = Category(name=cat_name)
                    db.session.add(cat)
                    db.session.commit()
                    
                db.session.add(Asset(unique_id=unique_id, name=name, owner=owner, category=cat))
                count += 1
            db.session.commit()
            flash(f'{count} Assets bulk imported successfully.', 'success')
            return redirect(url_for('main.index'))
        else:
            flash('Only CSV files are supported for bulk upload.', 'danger')
            return redirect(url_for('main.index'))

    # 2. Manual Single Asset Import
    name, owner = request.form.get('name'), request.form.get('owner')
    cat_opt = request.form.get('category_option')
    unique_id = request.form.get('unique_id')
    
    if name and owner and cat_opt and unique_id:
        if cat_opt == "NEW":
            new_cat_name = request.form.get('new_category_name').strip()
            cat = Category.query.filter_by(name=new_cat_name).first() or Category(name=new_cat_name)
            db.session.add(cat)
            db.session.commit()
        else: cat = db.session.get(Category, cat_opt)
        
        db.session.add(Asset(unique_id=unique_id, name=name, owner=owner, category=cat))
        db.session.commit()
        flash('Asset Added successfully.', 'success')
    else:
        flash('Please fill in Asset ID, Name, Owner, and Category.', 'danger')
        
    return redirect(url_for('main.index'))

@main.route('/admin/add_user', methods=['POST'])
@require_auth
def add_user():
    if not session.get('is_admin'):
        flash('Unauthorized Access. Admins only.', 'danger')
        return redirect(url_for('main.index'))
        
    new_username = request.form.get('username')
    new_password = request.form.get('password')
    
    if new_username and new_password:
        from app.models import User
        from werkzeug.security import generate_password_hash
        
        if User.query.filter_by(username=new_username).first():
            flash('Username already exists in the system.', 'danger')
        else:
            db.session.add(User(
                username=new_username, 
                password_hash=generate_password_hash(new_password), 
                is_admin=False
            ))
            db.session.commit()
            flash(f'User "{new_username}" successfully generated.', 'success')
            
    return redirect(url_for('main.index'))

@main.route('/admin/edit_user/<int:user_id>', methods=['POST'])
@csrf.exempt
@require_auth
def edit_user(user_id):
    if not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized Action. Admins only.'}), 403
        
    data = request.get_json()
    new_username = data.get('new_username', '').strip()
    
    if not new_username:
        return jsonify({'success': False, 'message': 'Invalid username payload format.'}), 400
        
    from app.models import User
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'success': False, 'message': 'Selected target user account does not mathematically exist.'}), 404
        
    if User.query.filter(User.id != user_id, User.username == new_username).first():
        return jsonify({'success': False, 'message': 'New Username already exists in the system!'}), 400
        
    old_username = user.username
    user.username = new_username
    
    # Optional Cascade: Update any active database transactions holding checkout instances
    active_txs = Transaction.query.filter_by(borrower_name=old_username, return_date=None).all()
    for tx in active_txs:
        tx.borrower_name = new_username
        
    db.session.commit()
    
    return jsonify({
        'success': True, 
        'message': f'Username successfully updated to parameter: {new_username}.'
    })

@main.route('/change_password', methods=['POST'])
@require_auth
def change_password():
    old_pw = request.form.get('old_password')
    new_pw = request.form.get('new_password')
    confirm_pw = request.form.get('confirm_password')
    
    if new_pw != confirm_pw:
        flash('New passwords mathematically failed to match!', 'danger')
        return redirect(url_for('main.index'))
        
    username = session.get('user')
    from app.models import User
    from werkzeug.security import check_password_hash, generate_password_hash
    
    user = User.query.filter_by(username=username).first()
    if not user or not check_password_hash(user.password_hash, old_pw):
        flash('Current password verification failed!', 'danger')
        return redirect(url_for('main.index'))
        
    user.password_hash = generate_password_hash(new_pw)
    db.session.commit()
    
    flash('Account security password officially modified!', 'success')
    return redirect(url_for('main.index'))

@main.route('/history')
@require_auth
def history():
    cat_id = request.args.get('category', 'all')
    sort_by = request.args.get('sort', 'borrow_date')
    order = request.args.get('order', 'desc')
    group_by = request.args.get('group', 'none')

    query = Transaction.query
    if cat_id != 'all':
        query = query.join(Asset).filter(Asset.category_id == int(cat_id))

    transactions = query.all()
    categories = Category.query.all()

    reverse_sort = (order == 'desc')
    if sort_by == 'asset':
        transactions.sort(key=lambda t: t.asset.name.lower(), reverse=reverse_sort)
    elif sort_by == 'category':
        transactions.sort(key=lambda t: t.asset.category.name.lower() if t.asset.category else 'zzzz', reverse=reverse_sort)
    elif sort_by == 'borrower':
        transactions.sort(key=lambda t: t.borrower_name.lower(), reverse=reverse_sort)
    elif sort_by == 'borrow_date':
        transactions.sort(key=lambda t: t.borrow_date, reverse=reverse_sort)
    elif sort_by == 'return_date':
        transactions.sort(key=lambda t: t.return_date if t.return_date else datetime.max, reverse=reverse_sort)

    grouped_transactions = None
    if group_by != 'none':
        from itertools import groupby
        if group_by == 'category':
            key_func = lambda t: t.asset.category.name if t.asset.category else 'General'
        elif group_by == 'asset':
            key_func = lambda t: t.asset.name
        elif group_by == 'borrower':
            key_func = lambda t: t.borrower_name
        
        transactions.sort(key=key_func)
        grouped_transactions = [(k, list(g)) for k, g in groupby(transactions, key=key_func)]

    return render_template('history.html', transactions=transactions, grouped_transactions=grouped_transactions,
                           categories=categories, current_category=cat_id, current_sort=sort_by,
                           current_order=order, current_group=group_by)

@main.route('/transfer/<int:id>', methods=['POST'])
@require_auth
def transfer_asset(id):
    asset = db.get_or_404(Asset, id)
    
    # Chain of Custody: Close previous active hold if exists.
    active_t = Transaction.query.filter_by(asset_id=id, return_date=None).first()
    if active_t:
        active_t.return_date = datetime.now()
        
    # Start the new transfer tracking
    new_t = Transaction(
        asset_id=id, 
        borrower_name=session.get('user'), 
        borrower_email='unknown', 
        witness_name=request.form.get('witness_name'),
        due_date=datetime.now() + timedelta(days=int(request.form.get('days')))
    )
    asset.status = 'Borrowed'
    asset.locked_until = None
    asset.locked_by = None
    db.session.add(new_t)
    db.session.commit()
    
    # Enforce history limit
    all_t = Transaction.query.filter_by(asset_id=id).order_by(Transaction.borrow_date.desc()).all()
    if len(all_t) > 3:
        for old_t in all_t[3:]:
            db.session.delete(old_t)
        db.session.commit()

    flash('Asset Transferred successfully into your custody.', 'success')
    return redirect(url_for('main.index'))

@main.route('/edit/<int:id>', methods=['GET', 'POST'])
@require_auth
def edit_asset(id):
    if session.get('user') != 'admin':
        flash('Unauthorized Access. Admins only.', 'danger')
        return redirect(url_for('main.index'))
    
    asset = db.get_or_404(Asset, id)
    categories = Category.query.all()
    
    if request.method == 'POST':
        name, owner = request.form.get('name'), request.form.get('owner')
        cat_opt = request.form.get('category_option')
        unique_id = request.form.get('unique_id')
        
        if name and owner and cat_opt:
            if cat_opt == "NEW":
                new_cat_name = request.form.get('new_category_name').strip()
                cat = Category.query.filter_by(name=new_cat_name).first() or Category(name=new_cat_name)
                db.session.add(cat)
                db.session.commit()
            else:
                cat = db.session.get(Category, cat_opt)
            
            asset.name = name
            asset.owner = owner
            asset.unique_id = unique_id
            asset.category = cat
            db.session.commit()
            flash('Asset Successfully Updated.', 'success')
            return redirect(url_for('main.index'))
        else:
            flash('Please fill in Name, Owner, and Category.', 'danger')

    return render_template('edit_asset.html', asset=asset, categories=categories)

@main.route('/delete/<int:id>', methods=['POST'])
@require_auth
def delete_asset(id):
    if session.get('user') != 'admin':
        flash('Unauthorized Access. Admins only.', 'danger')
        return redirect(url_for('main.index'))
    asset = db.get_or_404(Asset, id)
    Transaction.query.filter_by(asset_id=asset.id).delete()
    db.session.delete(asset)
    db.session.commit()
    flash('Asset safely deleted.', 'success')
    return redirect(url_for('main.index'))

@main.route('/export/inventory')
@require_auth
def export_inventory():
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'Asset Name', 'Category', 'Owner', 'Status'])
    for a in Asset.query.all():
        writer.writerow([a.unique_id if a.unique_id else a.id, a.name, a.category.name if a.category else 'None', a.owner, a.status])
    mem = BytesIO()
    mem.write(output.getvalue().encode('utf-8'))
    mem.seek(0)
    return send_file(mem, mimetype='text/csv', as_attachment=True, download_name='inventory.csv')

@main.route('/export/history')
@require_auth
def export_history():
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Asset Name', 'Borrower', 'Witness', 'Witness Email', 'Time Out', 'Time Returned'])
    for t in Transaction.query.all():
        t_out = t.borrow_date.strftime('%Y-%m-%d %I:%M:%S %p')
        t_in = t.return_date.strftime('%Y-%m-%d %I:%M:%S %p') if t.return_date else '-'
        writer.writerow([t.asset.name, t.borrower_name, t.witness_name, t.witness_email, t_out, t_in])
    mem = BytesIO()
    mem.write(output.getvalue().encode('utf-8'))
    mem.seek(0)
    return send_file(mem, mimetype='text/csv', as_attachment=True, download_name='history.csv')
