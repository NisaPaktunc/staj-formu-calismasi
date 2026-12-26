import { kabuk, oturum } from "./ortak.js";

kabuk("Sayfa açılamadı", await oturum());
