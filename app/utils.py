import os
import shutil
import socket
from datetime import datetime
from flask import session, current_app
from app.models import Transaction

def inject_globals():
    """Context processor exposing common globals into Jinja templating."""
    username = session.get('user')
    is_admin = session.get('is_admin', False)
    free_storage_gb = None
    total_users = 0
    all_users = []
    
    try:
        from app.models import User
        all_users = User.query.all()
        total_users = len(all_users)
    except: pass
    
    if is_admin:
        try:
            _, _, free = shutil.disk_usage(os.path.abspath(os.sep))
            free_storage_gb = round(free / (2**30), 2)
        except:
            pass
            
    return {
        'datetime': datetime, 
        'is_admin': is_admin, 
        'logged_in': username is not None, 
        'free_storage_gb': free_storage_gb,
        'total_users': total_users,
        'all_users': all_users
    }

def get_local_ip():
    """Identify host's NAT network mapping via UDP mock connection."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    finally:
        s.close()


