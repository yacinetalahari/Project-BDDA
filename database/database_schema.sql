-- database_schema.sql
CREATE DATABASE exam_platform;
\c exam_platform;

-- Table: departements
CREATE TABLE departements (
    id SERIAL PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    code VARCHAR(10) UNIQUE NOT NULL
);

-- Table: formations
CREATE TABLE formations (
    id SERIAL PRIMARY KEY,
    nom VARCHAR(200) NOT NULL,
    dept_id INTEGER REFERENCES departements(id),
    nb_modules INTEGER DEFAULT 7,
    niveau VARCHAR(20)
);

-- Table: professeurs
CREATE TABLE professeurs (
    id SERIAL PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    prenom VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE,
    dept_id INTEGER REFERENCES departements(id),
    specialite VARCHAR(200),
    charge_surveillance INTEGER DEFAULT 0,
    max_journalier INTEGER DEFAULT 3
);

-- Table: modules
CREATE TABLE modules (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    nom VARCHAR(200) NOT NULL,
    credits INTEGER DEFAULT 5,
    formation_id INTEGER REFERENCES formations(id),
    prof_id INTEGER REFERENCES professeurs(id),
    nb_etudiants INTEGER,
    pre_requis_id INTEGER REFERENCES modules(id)
);

-- Table: etudiants
CREATE TABLE etudiants (
    id SERIAL PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    prenom VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE,
    formation_id INTEGER REFERENCES formations(id),
    promo INTEGER,
    annee_etude INTEGER
);

-- Table: lieu_examen
CREATE TABLE lieu_examen (
    id SERIAL PRIMARY KEY,
    nom VARCHAR(100) NOT NULL,
    capacite INTEGER NOT NULL,
    type VARCHAR(50) CHECK (type IN ('amphi', 'salle', 'labo')),
    batiment VARCHAR(50),
    equipement TEXT,
    is_active BOOLEAN DEFAULT TRUE
);

-- Table: inscriptions (Students to Modules)
CREATE TABLE inscriptions (
    etudiant_id INTEGER REFERENCES etudiants(id),
    module_id INTEGER REFERENCES modules(id),
    note DECIMAL(4,2),
    PRIMARY KEY (etudiant_id, module_id)
);

-- Table: examens (Main exams table)
CREATE TABLE examens (
    id SERIAL PRIMARY KEY,
    module_id INTEGER REFERENCES modules(id),
    prof_surveillant INTEGER REFERENCES professeurs(id),
    salle_id INTEGER REFERENCES lieu_examen(id),
    date_heure TIMESTAMP NOT NULL,
    duree_minutes INTEGER DEFAULT 120,
    etat VARCHAR(20) DEFAULT 'planifie' CHECK (etat IN ('planifie', 'valide', 'annule')),
    CONSTRAINT unique_salle_time UNIQUE(salle_id, date_heure),
    CONSTRAINT unique_prof_time UNIQUE(prof_surveillant, date_heure)
);

-- Table: surveillance (For tracking professor assignments)
CREATE TABLE surveillance (
    id SERIAL PRIMARY KEY,
    examen_id INTEGER REFERENCES examens(id),
    prof_id INTEGER REFERENCES professeurs(id),
    role VARCHAR(50) DEFAULT 'surveillant'
);

-- Table: contraintes (For storing constraints)
CREATE TABLE contraintes (
    id SERIAL PRIMARY KEY,
    type VARCHAR(50),
    valeur TEXT,
    priorite INTEGER DEFAULT 1
);

-- Create indexes for performance
CREATE INDEX idx_examens_date ON examens(date_heure);
CREATE INDEX idx_examens_salle ON examens(salle_id, date_heure);
CREATE INDEX idx_inscriptions_module ON inscriptions(module_id);
CREATE INDEX idx_modules_formation ON modules(formation_id);
CREATE INDEX idx_etudiants_formation ON etudiants(formation_id);