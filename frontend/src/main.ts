import { defineElement, whenBooted } from "./boot";
import { defineCards } from "./cards";
import { ArbeitszeitPanel } from "./panel";
import { ArbeitszeitOverview } from "./view/overview";
defineElement("arbeitszeit-overview", ArbeitszeitOverview);
defineElement("arbeitszeit-panel", ArbeitszeitPanel);
whenBooted(defineCards);
