import { defineElement, whenBooted } from "./boot";
import { defineCards } from "./cards";
import { ArbeitszeitPanel } from "./panel";
defineElement("arbeitszeit-panel", ArbeitszeitPanel);
whenBooted(defineCards);
