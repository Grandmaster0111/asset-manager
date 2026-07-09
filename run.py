from app import create_app
from app.utils import get_local_ip

app = create_app()

if __name__ == '__main__':
    print(f"Network Access: http://{get_local_ip()}:8000")
    print(f"Local Access:   http://127.0.0.1:8000")
    app.run(host='0.0.0.0', port=8000, debug=True)
