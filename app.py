import os, sqlite3
from datetime import datetime
from functools import wraps
from math import radians, sin, cos, sqrt, atan2
import joblib, numpy as np
from flask import Flask, jsonify, render_template, request, session

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'medfind-demo-secret-key')
DB_PATH = 'medfind.db'
MODEL_PATH = 'ranking_model.joblib'
model = joblib.load(MODEL_PATH) if os.path.exists(MODEL_PATH) else None

PHARMACY_PASSWORDS = {
    'MedPlus Pharmacy': 'medplus123', 'Apollo Pharmacy': 'apollo123',
    'LifeCare Pharmacy': 'lifecare123', 'Sunrise Medical': 'sunrise123',
    'City Chemist': 'city123', 'Wellness Pharmacy': 'wellness123'
}

def get_db():
    conn = sqlite3.connect(DB_PATH); conn.row_factory = sqlite3.Row; return conn

def haversine(lat1, lon1, lat2, lon2):
    R=6371.0; dlat=radians(lat2-lat1); dlon=radians(lon2-lon1)
    a=sin(dlat/2)**2+cos(radians(lat1))*cos(radians(lat2))*sin(dlon/2)**2
    return R*2*atan2(sqrt(a),sqrt(1-a))

def user_id(): return session.get('user_id', 1)

def pharmacy_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'pharmacy_id' not in session: return jsonify({'error':'Login required'}),401
        return f(*args, **kwargs)
    return decorated

def freshness_info(value):
    minutes=max(0,int((datetime.now()-datetime.fromisoformat(value)).total_seconds()/60))
    return ('fresh' if minutes<30 else 'aging' if minutes<720 else 'stale', minutes)

def availability(q): return 'out_of_stock' if q<=0 else 'low_stock' if q<=10 else 'in_stock'

@app.route('/')
def index(): return render_template('index.html')

@app.route('/api/search')
def search():
    query=request.args.get('q','').strip(); lat=float(request.args.get('lat',20.2961)); lon=float(request.args.get('lon',85.8245))
    if not query: return jsonify([])
    conn=get_db()
    rows=conn.execute('''SELECT p.*,m.medicine_id,m.name AS medicine,m.generic_name,m.strength,m.form,i.quantity,i.last_updated,mp.price,mp.pack_size
        FROM pharmacies p JOIN inventory i ON i.pharmacy_id=p.pharmacy_id JOIN medicines m ON m.medicine_id=i.medicine_id
        LEFT JOIN medicine_prices mp ON mp.pharmacy_id=p.pharmacy_id AND mp.medicine_id=m.medicine_id
        WHERE lower(m.name) LIKE ? OR lower(m.generic_name) LIKE ? ORDER BY p.name''',(f'%{query.lower()}%',f'%{query.lower()}%')).fetchall()
    conn.close(); out=[]
    for r in rows:
        avail=availability(r['quantity']); fresh,mins=freshness_info(r['last_updated']); dist=round(haversine(lat,lon,r['latitude'],r['longitude']),2)
        av=2 if avail=='in_stock' else 1 if avail=='low_stock' else 0; fr=2 if fresh=='fresh' else 1 if fresh=='aging' else 0
        if model:
            try: score=round(float(model.predict_proba(np.array([[av,fr,dist,int(r['is_open'])]]))[0][1]),3)
            except Exception: score=0
        else: score=round(min(100,(40 if av==2 else 25 if av==1 else 0)+(30 if fr==2 else 15 if fr==1 else 0)+max(0,20-dist*2)+(10 if r['is_open'] else 0))/100,3)
        out.append({**dict(r),'availability':avail,'freshness':fresh,'last_updated_minutes_ago':mins,'distance_km':dist,'is_open':bool(r['is_open']),'is_24x7':bool(r['is_24x7']),'score':score})
    out.sort(key=lambda x:x['score'],reverse=True); return jsonify(out)

@app.route('/api/medicine/<int:medicine_id>')
def medicine_info(medicine_id):
    conn=get_db(); row=conn.execute('SELECT * FROM medicines WHERE medicine_id=?',(medicine_id,)).fetchone(); conn.close()
    return jsonify(dict(row)) if row else (jsonify({'error':'Medicine not found'}),404)

@app.route('/api/medicines')
def medicines():
    conn=get_db(); rows=conn.execute('SELECT medicine_id,name,generic_name,strength,form FROM medicines ORDER BY name').fetchall(); conn.close(); return jsonify([dict(r) for r in rows])

@app.route('/api/prices')
def prices():
    q=request.args.get('q','').strip(); conn=get_db()
    rows=conn.execute('''SELECT m.medicine_id,m.name AS medicine,m.strength,m.form,p.pharmacy_id,p.name AS pharmacy,p.address,p.phone,mp.price,mp.pack_size,i.quantity,p.is_open,p.is_24x7
      FROM medicines m JOIN medicine_prices mp ON mp.medicine_id=m.medicine_id JOIN pharmacies p ON p.pharmacy_id=mp.pharmacy_id LEFT JOIN inventory i ON i.pharmacy_id=p.pharmacy_id AND i.medicine_id=m.medicine_id
      WHERE lower(m.name) LIKE ? OR lower(m.generic_name) LIKE ? ORDER BY mp.price''',(f'%{q.lower()}%',f'%{q.lower()}%')).fetchall(); conn.close(); return jsonify([dict(r) for r in rows])

@app.route('/api/pharmacies')
def pharmacies():
    conn=get_db(); rows=conn.execute('SELECT * FROM pharmacies ORDER BY name').fetchall(); conn.close(); return jsonify([dict(r) for r in rows])

@app.route('/api/emergency')
def emergency():
    conn=get_db(); rows=conn.execute('SELECT * FROM pharmacies WHERE is_24x7=1 OR is_open=1 ORDER BY is_24x7 DESC,name').fetchall(); conn.close(); return jsonify([dict(r) for r in rows])

@app.route('/api/profile', methods=['GET','POST'])
def profile():
    conn=get_db(); uid=user_id()
    if request.method=='POST':
        d=request.get_json() or {}; name=d.get('name','Demo Patient').strip(); email=d.get('email','demo@medfind.local').strip(); loc=d.get('location','Bhubaneswar, Odisha').strip()
        conn.execute('UPDATE users SET name=?,email=?,location=? WHERE user_id=?',(name,email,loc,uid)); conn.commit()
    row=conn.execute('SELECT * FROM users WHERE user_id=?',(uid,)).fetchone(); conn.close(); return jsonify(dict(row))

@app.route('/api/favorites', methods=['GET','POST','DELETE'])
def favorites():
    conn=get_db(); uid=user_id()
    if request.method=='POST':
        pid=int((request.get_json() or {}).get('pharmacy_id')); conn.execute('INSERT OR IGNORE INTO favorites(user_id,pharmacy_id) VALUES (?,?)',(uid,pid)); conn.commit()
    elif request.method=='DELETE':
        pid=int((request.get_json() or {}).get('pharmacy_id')); conn.execute('DELETE FROM favorites WHERE user_id=? AND pharmacy_id=?',(uid,pid)); conn.commit()
    rows=conn.execute('SELECT p.* FROM favorites f JOIN pharmacies p ON p.pharmacy_id=f.pharmacy_id WHERE f.user_id=? ORDER BY p.name',(uid,)).fetchall(); conn.close(); return jsonify([dict(r) for r in rows])

@app.route('/api/history')
def history():
    conn=get_db(); rows=conn.execute('SELECT medicine_name,timestamp FROM searches WHERE user_id=? ORDER BY timestamp DESC LIMIT 10',(user_id(),)).fetchall(); conn.close(); return jsonify([dict(r) for r in rows])

@app.route('/api/notifications')
def notifications():
    conn=get_db(); rows=conn.execute('SELECT * FROM notifications WHERE user_id=? ORDER BY timestamp DESC',(user_id(),)).fetchall(); conn.close(); return jsonify([dict(r) for r in rows])

@app.route('/api/notifications/read', methods=['POST'])
def notifications_read():
    conn=get_db(); conn.execute('UPDATE notifications SET is_read=1 WHERE user_id=?',(user_id(),)); conn.commit(); conn.close(); return jsonify({'success':True})

@app.route('/api/search-log', methods=['POST'])
def search_log():
    d=request.get_json() or {}; q=d.get('medicine_name','').strip()
    if q:
        conn=get_db(); conn.execute('INSERT INTO searches(user_id,medicine_name,timestamp) VALUES (?,?,?)',(user_id(),q,datetime.now().isoformat())); conn.commit(); conn.close()
    return jsonify({'success':True})

@app.route('/api/reserve', methods=['POST'])
def reserve():
    d=request.get_json() or {}; pid=d.get('pharmacy_id'); medicine=d.get('medicine',''); qty=max(1,int(d.get('quantity',1)))
    conn=get_db(); row=conn.execute('SELECT medicine_id FROM medicines WHERE lower(name)=lower(?) OR lower(generic_name)=lower(?) LIMIT 1',(medicine,medicine)).fetchone()
    now=datetime.now().isoformat(); cur=conn.execute('INSERT INTO availability_requests(user_id,pharmacy_id,medicine_id,quantity,status,timestamp) VALUES (?,?,?,?,?,?)',(user_id(),pid,row['medicine_id'] if row else None,qty,'pending',now)); conn.commit(); conn.close()
    return jsonify({'request_id':cur.lastrowid,'status':'pending','message':'Availability request sent. The pharmacy can confirm it.'})

@app.route('/api/delivery', methods=['POST'])
def delivery():
    d=request.get_json() or {}; conn=get_db(); medicine=d.get('medicine_name','').strip(); row=conn.execute('SELECT medicine_id FROM medicines WHERE lower(name)=lower(?) LIMIT 1',(medicine,)).fetchone(); now=datetime.now().isoformat()
    cur=conn.execute('''INSERT INTO delivery_requests(user_id,pharmacy_id,medicine_id,medicine_name,quantity,address,phone,notes,status,timestamp) VALUES (?,?,?,?,?,?,?,?,?,?)''',(user_id(),d.get('pharmacy_id'),row['medicine_id'] if row else None,medicine,max(1,int(d.get('quantity',1))),d.get('address','').strip(),d.get('phone','').strip(),d.get('notes','').strip(),'requested',now))
    conn.execute('INSERT INTO notifications(user_id,title,message,type,timestamp) VALUES (?,?,?,?,?)',(user_id(),'Delivery request submitted',f'{medicine} delivery request #{cur.lastrowid} was recorded.','delivery',now)); conn.commit(); conn.close(); return jsonify({'success':True,'delivery_id':cur.lastrowid,'status':'requested'})

@app.route('/api/pharmacy/<int:pharmacy_id>/inventory')
@pharmacy_login_required
def pharmacy_inventory(pharmacy_id):
    if pharmacy_id!=session['pharmacy_id']: return jsonify({'error':'Not authorized'}),403
    conn=get_db(); rows=conn.execute('SELECT m.medicine_id,m.name,m.strength,m.form,i.quantity,i.last_updated FROM inventory i JOIN medicines m ON m.medicine_id=i.medicine_id WHERE i.pharmacy_id=? ORDER BY m.name',(pharmacy_id,)).fetchall(); conn.close()
    return jsonify([{**dict(r),'freshness':freshness_info(r['last_updated'])[0],'last_updated_minutes_ago':freshness_info(r['last_updated'])[1]} for r in rows])

@app.route('/api/pharmacy/<int:pharmacy_id>/inventory', methods=['POST'])
@pharmacy_login_required
def update_inventory(pharmacy_id):
    if pharmacy_id!=session['pharmacy_id']: return jsonify({'error':'Not authorized'}),403
    d=request.get_json() or {}; mid=d.get('medicine_id'); qty=max(0,int(d.get('quantity',0))); now=datetime.now().isoformat(); conn=get_db(); conn.execute('UPDATE inventory SET quantity=?,last_updated=? WHERE pharmacy_id=? AND medicine_id=?',(qty,now,pharmacy_id,mid)); conn.commit(); conn.close(); return jsonify({'success':True,'quantity':qty,'last_updated':now})

@app.route('/api/login', methods=['POST'])
def login():
    d=request.get_json() or {}; name=d.get('pharmacy_name',''); password=d.get('password','')
    if PHARMACY_PASSWORDS.get(name)!=password: return jsonify({'error':'Invalid pharmacy credential'}),401
    conn=get_db(); row=conn.execute('SELECT pharmacy_id,name FROM pharmacies WHERE name=?',(name,)).fetchone(); conn.close(); session['pharmacy_id']=row['pharmacy_id']; session['pharmacy_name']=row['name']; return jsonify({'success':True,'pharmacy_id':row['pharmacy_id'],'name':row['name']})

@app.route('/api/logout', methods=['POST'])
def logout(): session.clear(); return jsonify({'success':True})

@app.route('/api/session')
def get_session(): return jsonify({'logged_in':'pharmacy_id' in session,'pharmacy_id':session.get('pharmacy_id'),'name':session.get('pharmacy_name')})

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5000)),debug=False)
