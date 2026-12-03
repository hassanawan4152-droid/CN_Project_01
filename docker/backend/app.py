import os
import re
import socket
import base64
from urllib.parse import quote_plus

from dotenv import load_dotenv
load_dotenv()

import bcrypt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import Flask, request, jsonify
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required,
    get_jwt_identity, get_jwt, set_access_cookies, unset_jwt_cookies
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.exceptions import HTTPException

app = Flask(__name__)
app.config['JWT_SECRET_KEY'] = os.environ['JWT_SECRET_KEY']
app.config['JWT_TOKEN_LOCATION'] = ['cookies']
app.config['JWT_COOKIE_SECURE'] = True
app.config['JWT_COOKIE_SAMESITE'] = 'Lax'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = 900
app.config['SQLALCHEMY_DATABASE_URI'] = "mysql+pymysql://{}:{}@{}/{}".format(
    quote_plus(os.environ['DB_USER']),
    quote_plus(os.environ['DB_PASSWORD']),
    os.environ['DB_HOST'],
    os.environ['DB_NAME'],
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
jwt = JWTManager(app)

ENC_KEY = bytes.fromhex(os.environ['ENCRYPTION_KEY'])
def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except Exception:
        return '127.0.0.1'
    finally:
        s.close()


LAB_IP = os.environ.get('LAB_IP') or local_ip()

USERNAME_RE = re.compile(r'^[A-Za-z0-9_]{3,30}$')
ROLL_RE = re.compile(r'^[A-Z]{2,6}[0-9]{4,6}$')
PHONE_RE = re.compile(r'^\+?[0-9]{7,15}$')
ROOM_TYPES = {'single', 'double', 'triple'}


def encrypt(text):
    nonce = os.urandom(12)
    ct = AESGCM(ENC_KEY).encrypt(nonce, text.encode(), None)
    return base64.b64encode(nonce + ct).decode()


def decrypt(text):
    data = base64.b64decode(text)
    nonce, ct = data[:12], data[12:]
    return AESGCM(ENC_KEY).decrypt(nonce, ct, None).decode()


def err(message, code):
    return jsonify({'error': message}), code


def body():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}


def is_admin():
    return get_jwt().get('role') == 'admin'


def parse_record(d):
    name = str(d.get('name', '')).strip()
    roll = str(d.get('roll_number', '')).strip().upper()
    room = str(d.get('room_type', '')).strip().lower()
    phone = str(d.get('guardian_phone', '')).strip()
    if not name or len(name) > 100:
        return None, 'Name is required (max 100 characters)'
    if not ROLL_RE.match(roll):
        return None, 'Invalid roll number'
    if room not in ROOM_TYPES:
        return None, 'Room type must be single, double or triple'
    if not PHONE_RE.match(phone):
        return None, 'Invalid guardian phone number'
    return (name, roll, room, phone), None


def serialize(r):
    return {'id': r.id, 'name': r.name, 'roll_number': r.roll_number,
            'room_type': r.room_type,
            'guardian_phone': decrypt(r.guardian_phone)}


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='user', nullable=False)


class Record(db.Model):
    __tablename__ = 'records'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    roll_number = db.Column(db.String(20), unique=True, nullable=False)
    room_type = db.Column(db.String(20), nullable=False)
    guardian_phone = db.Column(db.String(255), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))


@jwt.unauthorized_loader
def on_missing_token(reason):
    return err('Not logged in', 401)


@jwt.invalid_token_loader
def on_invalid_token(reason):
    return err('Invalid token', 401)


@jwt.expired_token_loader
def on_expired_token(header, payload):
    return err('Token expired', 401)


@app.errorhandler(HTTPException)
def on_http_error(e):
    return err(e.description, e.code)


@app.errorhandler(Exception)
def on_server_error(e):
    app.logger.exception(e)
    return err('Internal server error', 500)


@app.route('/api/v1/health')
def health():
    db_ok = True
    try:
        db.session.execute(db.text('SELECT 1'))
    except Exception:
        db_ok = False
    return jsonify({'hostname': socket.gethostname(),
                    'ip': LAB_IP, 'db': db_ok})


@app.route('/api/v1/auth/register', methods=['POST'])
def register():
    d = body()
    username = str(d.get('username', '')).strip()
    password = str(d.get('password', ''))
    if not USERNAME_RE.match(username):
        return err('Username must be 3-30 letters, digits or underscore', 400)
    if len(password) < 8 or len(password.encode()) > 72:
        return err('Password must be 8 to 72 characters', 400)
    if User.query.filter_by(username=username).first():
        return err('Username already taken', 400)
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    db.session.add(User(username=username, password=hashed, role='user'))
    db.session.commit()
    return jsonify({'message': 'Registered'}), 201


@app.route('/api/v1/auth/login', methods=['POST'])
def login():
    d = body()
    username = str(d.get('username', ''))
    password = str(d.get('password', ''))
    if not username or not password:
        return err('Username and password are required', 400)
    u = User.query.filter_by(username=username).first()
    if not u or not bcrypt.checkpw(password.encode(), u.password.encode()):
        return err('Invalid credentials', 401)
    token = create_access_token(
        identity=str(u.id),
        additional_claims={'role': u.role, 'username': u.username})
    resp = jsonify({'message': 'Login successful'})
    set_access_cookies(resp, token)
    return resp, 200


@app.route('/api/v1/auth/logout', methods=['POST'])
@jwt_required()
def logout():
    resp = jsonify({'message': 'Logged out'})
    unset_jwt_cookies(resp)
    return resp, 200


@app.route('/api/v1/auth/me')
@jwt_required()
def me():
    c = get_jwt()
    return jsonify({'username': c.get('username'), 'role': c.get('role')})


@app.route('/api/v1/auth/password', methods=['PUT'])
@jwt_required()
def change_password():
    d = body()
    old = str(d.get('old_password', ''))
    new = str(d.get('new_password', ''))
    if not old or not new:
        return err('Old and new password are required', 400)
    if len(new) < 8 or len(new.encode()) > 72:
        return err('New password must be 8 to 72 characters', 400)
    u = db.session.get(User, int(get_jwt_identity()))
    if not u or not bcrypt.checkpw(old.encode(), u.password.encode()):
        return err('Wrong password', 401)
    u.password = bcrypt.hashpw(new.encode(), bcrypt.gensalt()).decode()
    db.session.commit()
    return jsonify({'message': 'Password updated'})


@app.route('/api/v1/records', methods=['POST'])
@jwt_required()
def add_record():
    parsed, problem = parse_record(body())
    if problem:
        return err(problem, 400)
    name, roll, room, phone = parsed
    if Record.query.filter_by(roll_number=roll).first():
        return err('An application already exists for this roll number', 400)
    db.session.add(Record(name=name, roll_number=roll, room_type=room,
                          guardian_phone=encrypt(phone),
                          user_id=int(get_jwt_identity())))
    db.session.commit()
    return jsonify({'message': 'Application submitted'}), 201


@app.route('/api/v1/records/mine', methods=['GET'])
@jwt_required()
def my_records():
    rows = Record.query.filter_by(user_id=int(get_jwt_identity())).all()
    return jsonify({'data': [serialize(r) for r in rows]})


@app.route('/api/v1/records', methods=['GET'])
@jwt_required()
def get_records():
    if not is_admin():
        return err('Forbidden', 403)
    return jsonify({'data': [serialize(r) for r in Record.query.all()]})


@app.route('/api/v1/records/<int:rid>', methods=['DELETE'])
@jwt_required()
def delete_record(rid):
    if not is_admin():
        return err('Forbidden', 403)
    r = db.session.get(Record, rid)
    if not r:
        return err('Record not found', 404)
    db.session.delete(r)
    db.session.commit()
    return jsonify({'message': 'Record deleted'})


@app.cli.command('init-db')
def init_db():
    db.create_all()
    print('tables created')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host=os.environ.get('BIND_HOST', '127.0.0.1'),
            port=int(os.environ.get('PORT', '8000')))
