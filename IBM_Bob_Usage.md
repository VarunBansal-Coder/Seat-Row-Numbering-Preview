# IBM Bob Usage Guide - Seat Row Numbering Preview

This document outlines how **IBM Bob** was applied to create the **Seat Row Numbering Preview** application.

## 1. Role & Persona Definition
IBM Bob acted as a **Senior Python Desktop Developer** focused on grid layout generation, custom numbering rule engines, and seating chart rendering in Tkinter.

## 2. Prompt Engineering Strategy
* **Numbering Skip Logic:** Instructed Bob to write a row generation loop that skips designated numbers (such as Row 13) while maintaining continuous seat letter labeling.
* **Grid Seating Renderer:** Created a clean visual seat map canvas displaying configured cabin layouts.

## 3. Iterative Refinement & Collaboration Workflow
1. **Configuration Sidebar:** Built structured input fields for row counts and seat configurations.
2. **Seating Map Canvas:** Rendered seat blocks with clear alphanumeric labels.
3. **Rule Toggle:** Added checkboxes to enforce skipped-row rules dynamically.

## 4. Verification & Testing
Tested row numbering sequences and verified seat map redraw accuracy across layout changes.