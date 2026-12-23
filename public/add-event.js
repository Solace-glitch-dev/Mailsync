import { initializeApp } from "https://www.gstatic.com/firebasejs/11.0.2/firebase-app.js";
import { getDatabase, ref, push, serverTimestamp } from "https://www.gstatic.com/firebasejs/11.0.2/firebase-database.js";
import {
  initializeAuth,
  browserSessionPersistence,
  signInWithEmailAndPassword,
  onAuthStateChanged,
  signOut
} from "https://www.gstatic.com/firebasejs/11.0.2/firebase-auth.js";

const firebaseConfig = {
  apiKey: "AIzaSyDd8fkwQeOOC1Gd0kopwPX23vluL4mhDGg",
  authDomain: "mailsync-bd07e.firebaseapp.com",
  databaseURL: "https://mailsync-bd07e-default-rtdb.asia-southeast1.firebasedatabase.app",
  projectId: "mailsync-bd07e",
  storageBucket: "mailsync-bd07e.firebasestorage.app",
  messagingSenderId: "154739555388",
  appId: "G-SZB2F2W3BF"
};

const app = initializeApp(firebaseConfig);
const db = getDatabase(app);
// Login lasts only until the browser tab is closed
const auth = initializeAuth(app, { persistence: browserSessionPersistence });

// Firebase logs in by email, so a username "abc" is the account "abc@nust-events.local"
const LOGIN_DOMAIN = "@nust-events.local";

const form = document.getElementById("event-form");
const submitBtn = document.getElementById("submit-btn");
const message = document.getElementById("form-message");

// "required" alone accepts spaces only, so flag blank text as invalid too
form.addEventListener("input", (e) => {
  const field = e.target;
  field.setCustomValidity(field.value && !field.value.trim() ? "Please fill out this field." : "");
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const data = new FormData(form);
  const value = (name) => String(data.get(name)).trim();

  submitBtn.disabled = true;
  message.textContent = "Adding event...";
  const slowTimer = setTimeout(() => {
    message.textContent = "Still waiting for the connection. Please keep this page open.";
  }, 10000);

  try {
    await push(ref(db, "Society Events"), {
      Name: value("Name"),
      Time: value("Time").slice(0, 10),
      Venue: value("Venue"),
      Tag: value("Tag"),
      Description: value("Description"),
      HostedBy: value("HostedBy"),
      CreatedAt: serverTimestamp()
    });
    form.reset();
    message.textContent = "Event added. It now appears on the events page.";
  } catch (error) {
    console.error("Firebase write failed:", error);
    message.textContent = "Could not add the event. Please try again.";
  } finally {
    clearTimeout(slowTimer);
    submitBtn.disabled = false;
  }
});

const loginForm = document.getElementById("login-form");
const loginBtn = document.getElementById("login-btn");
const loginMessage = document.getElementById("login-message");

// Show the login form or the event form depending on who is signed in
onAuthStateChanged(auth, (user) => {
  loginForm.hidden = Boolean(user);
  form.hidden = !user;
});

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();

  const data = new FormData(loginForm);
  const username = String(data.get("username")).trim().toLowerCase();

  loginBtn.disabled = true;
  loginMessage.textContent = "Logging in...";

  try {
    await signInWithEmailAndPassword(auth, username + LOGIN_DOMAIN, String(data.get("password")));
    loginForm.reset();
    loginMessage.textContent = "";
  } catch (error) {
    console.error("Login failed:", error);
    const wrongDetails = [
      "auth/invalid-credential",
      "auth/invalid-email",
      "auth/user-not-found",
      "auth/wrong-password"
    ];
    loginMessage.textContent = wrongDetails.includes(error.code)
      ? "Wrong username or password."
      : `Could not log in (${error.code || "unknown error"}).`;
  } finally {
    loginBtn.disabled = false;
  }
});

document.getElementById("logout-btn").addEventListener("click", async () => {
  await signOut(auth);
  form.reset();
  message.textContent = "";
});
