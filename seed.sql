INSERT INTO apps VALUES ('Mail','IT'),('Directory','IT'),('Payments','Finance'),
 ('Pipeline','Sales'),('Repository','Engineering'),('People','HR');
INSERT INTO apps SELECT 'Workspace '||lpad(i::text,3,'0'),'Operations' FROM generate_series(1,194) i;
INSERT INTO policy VALUES ('Analyst','Payments','Create'),('Controller','Payments','Approve'),
 ('Developer','Repository','Write'),('Recruiter','People','Edit'),('Sales rep','Pipeline','Edit');
INSERT INTO policy SELECT DISTINCT job,a.app,'Read' FROM policy CROSS JOIN apps a
 WHERE a.app IN ('Mail','Directory') OR a.app LIKE 'Workspace %';

INSERT INTO employees(name,job,active)
SELECT (ARRAY['Aditi','Neel','Tara','Rohan','Mira','Vihaan','Isha','Dev','Riya','Arun',
 'Anika','Aman','Neha','Sahil','Sana','Karan','Kavya','Raj','Nisha','Om'])[1+(i-1)%20]
 ||' '||(ARRAY['Rao','Mehta','Sen','Shah','Jain','Bose','Nair','Kapoor','Iyer','Patel',
 'Verma','Khan','Das','Joshi','Singh','Gupta','Roy','Ali','Paul','Soni','Bhat','Sharma','Kaur','Kumar','Puri'])[1+(i-1)/20],
 (ARRAY['Analyst','Controller','Developer','Recruiter','Sales rep'])[1+(i-1)%5],i%37<>0
FROM generate_series(1,500) i ORDER BY i;
INSERT INTO grants(employee,app,privilege,last_used)
 SELECT e.id,p.app,p.privilege,current_date-
 CASE WHEN p.app='Mail' AND e.id%7=1 THEN 120 ELSE (e.id*13+length(p.app))%75 END
 FROM employees e JOIN policy p USING(job)
 WHERE p.app NOT LIKE 'Workspace %' OR p.app='Workspace '||lpad(((e.id-1)%194+1)::text,3,'0');
INSERT INTO grants(employee,app,privilege,last_used)
 SELECT id,'Payments','Approve',current_date-5 FROM employees WHERE job='Analyst' AND id%3=1;
INSERT INTO grants(employee,app,privilege,last_used)
 SELECT id,'Directory','Admin',current_date-3 FROM employees WHERE id%9=0;
INSERT INTO events(actor,action,employee,details)
 SELECT 'demo','Import',id,job||CASE WHEN active THEN '' ELSE ' • departed with residual access' END FROM employees;
