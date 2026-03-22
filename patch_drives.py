import re

with open('templates/student/drives.html', 'r') as f:
    content = f.read()

old_form = """<form method="GET" action="{{ url_for('student.drives') }}" class="row g-2 align-items-end">                                                                        <div class="col-md-8">
                <label class="form-label">Search</label>
                <input type="text" name="search" class="form-control" value="{{ search }}" placeholder="Search by job title, company, or location">                         </div>
            <div class="col-md-2">
                <button type="submit" class="btn btn-primary w-100">Search</button>                                                                                         </div>
            <div class="col-md-2">
                <a href="{{ url_for('student.drives') }}" class="btn btn-outline-secondary w-100">Clear</a>                                                                 </div>
        </form>"""

# Using regex to replace the form because of possible whitespace differences
new_form = """<form method="GET" action="{{ url_for('student.drives') }}" class="row g-2 align-items-end">
            <div class="col-md-5">
                <label class="form-label">Search</label>
                <input type="text" name="search" class="form-control" value="{{ search }}" placeholder="Search title, company...">
            </div>
            <div class="col-md-2">
                <label class="form-label">Job Type</label>
                <select name="job_type" class="form-select">
                    <option value="">All</option>
                    <option value="Full-time" {% if job_type == 'Full-time' %}selected{% endif %}>Full-time</option>
                    <option value="Internship" {% if job_type == 'Internship' %}selected{% endif %}>Internship</option>
                </select>
            </div>
            <div class="col-md-2">
                <label class="form-label">Sort</label>
                <select name="sort" class="form-select">
                    <option value="">Newest</option>
                    <option value="cgpa_asc" {% if sort == 'cgpa_asc' %}selected{% endif %}>Req CGPA</option>
                    <option value="deadline_asc" {% if sort == 'deadline_asc' %}selected{% endif %}>Deadline</option>
                </select>
            </div>
            <div class="col-md-2">
                <button type="submit" class="btn btn-primary w-100">Filter</button>
            </div>
            <div class="col-md-1">
                <a href="{{ url_for('student.drives') }}" class="btn btn-outline-secondary w-100">Clear</a>
            </div>
        </form>"""

content = re.sub(r'<form method="GET" action="{{ url_for\(\'student.drives\'\) }}".*?</form>', new_form, content, flags=re.DOTALL)

with open('templates/student/drives.html', 'w') as f:
    f.write(content)
