import { defineElement } from "./boot";
import { ArbeitszeitPanel } from "./panel";
import { ArbeitszeitOverview } from "./view/overview";
defineElement("arbeitszeit-overview", ArbeitszeitOverview);
defineElement("arbeitszeit-panel", ArbeitszeitPanel);
