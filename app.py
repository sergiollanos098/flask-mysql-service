import os, time, random
from flask import Flask, request
from flask_restx import Api, Resource, fields
from models import db, Patient, Appointment
from faker import Faker

app = Flask(__name__)

DB_USER = os.getenv("MYSQL_USER", "root")
DB_PASS = os.getenv("MYSQL_PASSWORD", "root")
DB_HOST = os.getenv("MYSQL_HOST", "db")
DB_NAME = os.getenv("MYSQL_DB", "patientsdb")
SEED_SIZE = int(os.getenv("SEED_SIZE", "20000"))

app.config["SQLALCHEMY_DATABASE_URI"] = f"mysql+mysqlconnector://{DB_USER}:{DB_PASS}@{DB_HOST}:3306/{DB_NAME}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
api = Api(app, version="1.0", title="Patients API", description="CRUD de pacientes y citas", doc="/swagger")
faker = Faker()

# Swagger Models
patient_model = api.model("Patient", {
    "id": fields.Integer(readOnly=True),
    "name": fields.String(required=True),
    "age": fields.Integer(required=True)
})

appointment_model = api.model("Appointment", {
    "id": fields.Integer(readOnly=True),
    "patient_id": fields.Integer(required=True),
    "date": fields.String,
    "description": fields.String
})

# Serializers
def serialize_patient(p): return {"id": p.id, "name": p.name, "age": p.age}
def serialize_appointment(a): return {"id": a.id, "patient_id": a.patient_id, "date": a.date, "description": a.description}

# Espera que MySQL esté listo
def wait_for_db():
    from sqlalchemy import create_engine
    uri = f"mysql+mysqlconnector://{DB_USER}:{DB_PASS}@{DB_HOST}:3306/{DB_NAME}"
    engine = create_engine(uri)
    for _ in range(30):
        try:
            conn = engine.connect(); conn.close()
            print("✅ DB lista"); return
        except:
            print("⏳ Esperando DB..."); time.sleep(2)
    raise RuntimeError("❌ No se pudo conectar a la DB")

# Seed inicial
def seed_data():
    if Patient.query.first(): return
    print(f"🚀 Insertando {SEED_SIZE} pacientes...")
    batch = [Patient(name=faker.name(), age=faker.random_int(min=1, max=90)) for _ in range(SEED_SIZE)]
    db.session.bulk_save_objects(batch); db.session.commit()
    print("✅ Pacientes insertados.")

    print("🚀 Insertando citas...")
    ids = [p.id for p in Patient.query.limit(5000).all()]
    appointments = [Appointment(patient_id=random.choice(ids), date=faker.date_this_decade().isoformat(), description=faker.sentence()) for _ in range(5000)]
    db.session.bulk_save_objects(appointments); db.session.commit()
    print("✅ Citas insertadas.")

# --- Endpoints ---
ns_pat = api.namespace("patients")
ns_app = api.namespace("appointments")

@ns_pat.route("/")
class Patients(Resource):
    def get(self):
        return [serialize_patient(p) for p in Patient.query.limit(1000).all()]
    @ns_pat.expect(patient_model)
    def post(self):
        d = request.json; p = Patient(name=d["name"], age=d["age"])
        db.session.add(p); db.session.commit(); return serialize_patient(p), 201

@ns_pat.route("/<int:id>")
class PatientItem(Resource):
    def get(self, id): return serialize_patient(Patient.query.get_or_404(id))
    @ns_pat.expect(patient_model)
    def put(self, id):
        p = Patient.query.get_or_404(id); d = request.json
        p.name, p.age = d.get("name", p.name), d.get("age", p.age)
        db.session.commit(); return serialize_patient(p)
    def delete(self, id):
        p = Patient.query.get_or_404(id); db.session.delete(p); db.session.commit()
        return {"message":"Paciente eliminado"}

@ns_app.route("/")
class Appointments(Resource):
    def get(self):
        return [serialize_appointment(a) for a in Appointment.query.limit(1000).all()]
    @ns_app.expect(appointment_model)
    def post(self):
        d = request.json; a = Appointment(patient_id=d["patient_id"], date=d.get("date"), description=d.get("description"))
        db.session.add(a); db.session.commit(); return serialize_appointment(a), 201

@ns_app.route("/<int:id>")
class AppointmentItem(Resource):
    def get(self, id): return serialize_appointment(Appointment.query.get_or_404(id))
    @ns_app.expect(appointment_model)
    def put(self, id):
        a = Appointment.query.get_or_404(id); d = request.json
        a.date, a.description = d.get("date", a.date), d.get("description", a.description)
        db.session.commit(); return serialize_appointment(a)
    def delete(self, id):
        a = Appointment.query.get_or_404(id); db.session.delete(a); db.session.commit()
        return {"message":"Cita eliminada"}

if __name__ == "__main__":
    wait_for_db()
    with app.app_context():
        db.create_all(); seed_data()
    app.run(host="0.0.0.0", port=5000)
