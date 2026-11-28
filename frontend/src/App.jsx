import { useEffect, useState } from 'react';
import { api } from './api.js';

const ROOMS = ['single', 'double', 'triple'];
const TITLES = {
  apply: 'Apply for Hostel Room',
  mine: 'My Applications',
  profile: 'My Profile',
  all: 'All Applications',
};

function Alert({ a }) {
  return a ? <div className={'alert ' + a.type}>{a.text}</div> : null;
}

function Field({ label, ...props }) {
  return (
    <>
      <label>{label}</label>
      <input {...props} />
    </>
  );
}

function Auth({ onLogin }) {
  const [tab, setTab] = useState('login');
  const [f, setF] = useState({ username: '', password: '' });
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    const r = await api('/auth/' + tab, 'POST', f);
    setBusy(false);
    if (!r.ok) return setNote({ type: 'error', text: r.data.error || 'Request failed' });
    if (tab === 'register') {
      setTab('login');
      return setNote({ type: 'success', text: 'Account created. Please sign in.' });
    }
    onLogin();
  }

  return (
    <div className="center">
      <form className="card auth" onSubmit={submit}>
        <h2>ITU Hostel Portal</h2>
        <div className="tabs">
          <button type="button" className={tab === 'login' ? 'on' : ''} onClick={() => setTab('login')}>Sign In</button>
          <button type="button" className={tab === 'register' ? 'on' : ''} onClick={() => setTab('register')}>Register</button>
        </div>
        <Field label="Username" value={f.username} onChange={set('username')} autoComplete="username" />
        <Field label="Password" type="password" value={f.password} onChange={set('password')} autoComplete={tab === 'login' ? 'current-password' : 'new-password'} />
        <Alert a={note} />
        <button className="btn" disabled={busy}>{tab === 'login' ? 'Sign In' : 'Create Account'}</button>
      </form>
    </div>
  );
}

function Apply() {
  const empty = { name: '', roll_number: '', room_type: 'single', guardian_phone: '' };
  const [f, setF] = useState(empty);
  const [note, setNote] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    const r = await api('/records', 'POST', f);
    if (!r.ok) return setNote({ type: 'error', text: r.data.error || 'Submission failed' });
    setNote({ type: 'success', text: 'Application submitted' });
    setF(empty);
  }

  return (
    <form className="card narrow" onSubmit={submit}>
      <Field label="Full Name" value={f.name} onChange={set('name')} maxLength={100} />
      <Field label="Roll Number" value={f.roll_number} onChange={set('roll_number')} placeholder="BSCS25077" />
      <label>Room Type</label>
      <select value={f.room_type} onChange={set('room_type')}>
        {ROOMS.map((r) => <option key={r} value={r}>{r}</option>)}
      </select>
      <Field label="Guardian Phone (stored encrypted)" type="tel" value={f.guardian_phone} onChange={set('guardian_phone')} placeholder="+923001234567" />
      <Alert a={note} />
      <button className="btn">Submit Application</button>
    </form>
  );
}

function Records({ admin }) {
  const [rows, setRows] = useState(null);

  async function load() {
    const r = await api(admin ? '/records' : '/records/mine');
    setRows(r.ok ? r.data.data : []);
  }

  useEffect(() => { load(); }, [admin]);

  async function remove(id) {
    if (!window.confirm('Delete this application?')) return;
    await api('/records/' + id, 'DELETE');
    load();
  }

  const count = (t) => (rows || []).filter((r) => r.room_type === t).length;

  return (
    <>
      {admin && rows && (
        <div className="stats">
          <div className="card stat"><b>{rows.length}</b><span>Total</span></div>
          {ROOMS.map((t) => (
            <div className="card stat" key={t}><b>{count(t)}</b><span>{t}</span></div>
          ))}
        </div>
      )}
      <div className="card">
        {rows && rows.length === 0 && <div className="empty">No applications yet</div>}
        {rows && rows.length > 0 && (
          <table>
            <thead>
              <tr><th>ID</th><th>Name</th><th>Roll Number</th><th>Room</th><th>Guardian Phone</th>{admin && <th></th>}</tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td>#{r.id}</td>
                  <td>{r.name}</td>
                  <td>{r.roll_number}</td>
                  <td><span className={'badge ' + r.room_type}>{r.room_type}</span></td>
                  <td>{r.guardian_phone}</td>
                  {admin && <td><button className="del" onClick={() => remove(r.id)}>Delete</button></td>}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}

function Profile({ user }) {
  const blank = { old_password: '', new_password: '' };
  const [f, setF] = useState(blank);
  const [note, setNote] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    const r = await api('/auth/password', 'PUT', f);
    if (!r.ok) return setNote({ type: 'error', text: r.data.error || 'Failed' });
    setNote({ type: 'success', text: 'Password updated' });
    setF(blank);
  }

  return (
    <div className="grid2">
      <div className="card">
        <h3>Account</h3>
        <label>Username</label>
        <div>{user.username}</div>
        <label>Role</label>
        <span className={'badge ' + user.role}>{user.role}</span>
      </div>
      <form className="card" onSubmit={submit}>
        <h3>Change Password</h3>
        <Field label="Current Password" type="password" value={f.old_password} onChange={set('old_password')} />
        <Field label="New Password (min 8 characters)" type="password" value={f.new_password} onChange={set('new_password')} />
        <Alert a={note} />
        <button className="btn">Update Password</button>
      </form>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const [view, setView] = useState('apply');

  async function loadMe() {
    const r = await api('/auth/me');
    setUser(r.ok ? r.data : null);
    if (r.ok) setView(r.data.role === 'admin' ? 'all' : 'apply');
    setReady(true);
  }

  useEffect(() => {
    loadMe();
    const expired = () => setUser(null);
    window.addEventListener('session-expired', expired);
    return () => window.removeEventListener('session-expired', expired);
  }, []);

  async function logout() {
    await api('/auth/logout', 'POST');
    setUser(null);
  }

  if (!ready) return null;

  const admin = user && user.role === 'admin';
  const nav = [
    ['apply', 'Apply for Room'],
    ['mine', 'My Applications'],
    ['profile', 'My Profile'],
    ...(admin ? [['all', 'All Applications']] : []),
  ];

  return (
    <>
      <div className="topbar">
        <h1>ITU Hostel Management System</h1>
        {user && (
          <div className="who">
            <span>{user.username} ({user.role})</span>
            <button className="btn-out" onClick={logout}>Sign Out</button>
          </div>
        )}
      </div>
      {!user ? (
        <Auth onLogin={loadMe} />
      ) : (
        <div className="shell">
          <div className="side">
            {nav.map(([k, t]) => (
              <button key={k} className={view === k ? 'on' : ''} onClick={() => setView(k)}>{t}</button>
            ))}
          </div>
          <div className="main">
            <h2>{TITLES[view]}</h2>
            {view === 'apply' && <Apply />}
            {view === 'mine' && <Records admin={false} />}
            {view === 'all' && <Records admin />}
            {view === 'profile' && <Profile user={user} />}
          </div>
        </div>
      )}
    </>
  );
}
