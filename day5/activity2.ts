/** A Patient interface with properties like 
patientId, name, age, and medicalHistory --> another nested.
// medicalHistory --> type (string, fromWhen (Date), familyHistory (boolean) */

interface MedicalHistory {
    type: string;
    fromWhen: Date;
    familyHistory: boolean;
}

interface Patient {
    patientId: number;
    name: string;
    age: number;
    medicalHistory: MedicalHistory;
}

// Below function adds a new patient to an array of patients.
function addPatient(patients: Patient[], newPatient: Patient): Patient[] {
    patients.push(newPatient);
    return patients;
}

// Below function displays the details of all patients.
function displayPatients(patients: Patient[]): void {
    for (const patient of patients) {
        console.log(`Patient ID: ${patient.patientId}`);
        console.log(`Name: ${patient.name}`);
        // check if age is above 60 and display a message Senior Citizen if true
        if (patient.age > 60) {
            console.log("Senior Citizen");
        }
        console.log(`Age: ${patient.age}`);
        console.log(`Medical History: ${JSON.stringify(patient.medicalHistory)}`);
    }
}

// Below function displays patients category using a case statement based on their medical history type.
function displayPatientCategory(patients: Patient[]): void {
    for (const patient of patients) {
        switch (patient.medicalHistory.type) {
            case "Diabetes":
                console.log(`Patient ${patient.name} has Diabetes.`);
                break;
            case "Hypertension":
                console.log(`Patient ${patient.name} has Hypertension.`);
                break;
            case "None":
                console.log(`Patient ${patient.name} has no medical condition.`);
                break;
            default:
                console.log(`Patient ${patient.name} has a different medical condition.`);
        }
    }
}

// Below function uses a while loop to allow the user to add multiple patients until they choose to stop
function addMultiplePatients(): Patient[] {
    let patients: Patient[] = [];
    let addMore = true; 
    while (addMore) {
        const patientId = parseInt(prompt("Enter Patient ID:") || "0");
        const name = prompt("Enter Patient Name:") || "";
        const age = parseInt(prompt("Enter Patient Age:") || "0");
        const medicalType = prompt("Enter Medical History Type:") || "";
        const fromWhen = new Date(prompt("Enter Medical History From When (YYYY-MM-DD):") || "2000-01-01");
        const familyHistory = prompt("Does the patient have a family history? (yes/no):") === "yes";    
        
        const newPatient: Patient = {
            patientId,
            name,
            age,
            medicalHistory: {
                type: medicalType,
                fromWhen,
                familyHistory
            }
        };

        patients = addPatient(patients, newPatient);

        const continueAdding = prompt("Do you want to add another patient? (yes/no):") === "yes";
        if (!continueAdding) {
            addMore = false;
        }
    }
    return patients;
}

let patients1: Patient[] = [];

patients1 = addPatient(patients1, {
    patientId: 1,
    name: "John Doe",
    age: 65,
    medicalHistory: {
        type: "Diabetes",
        fromWhen: new Date("2015-01-01"),
        familyHistory: true
    }
});

if (typeof prompt === "function") {
    patients1.push(...addMultiplePatients());
}

displayPatients(patients1);
displayPatientCategory(patients1);