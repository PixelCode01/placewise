import re

with open('templates/base.html', 'r') as f:
    content = f.read()

# adding a JS snippet before </body>
js_code = """
    <script>
    document.addEventListener("DOMContentLoaded", function() {
        const currentPath = window.location.pathname;
        const navLinks = document.querySelectorAll('.sidebar a, #mobileNav a');
        navLinks.forEach(link => {
            if (link.getAttribute('href') === currentPath) {
                link.classList.add('active');
                if(link.classList.contains('btn-outline-light')) {
                    link.classList.remove('btn-outline-light');
                    link.classList.add('btn-light', 'text-dark');
                }
            }
        });
    });
    </script>
</body>"""

content = content.replace("</body>", js_code)

with open('templates/base.html', 'w') as f:
    f.write(content)
