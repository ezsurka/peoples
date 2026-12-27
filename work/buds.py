from collections import Counter
import re
def parse_kalmar():
 out=[]
 for page,t in enumerate(open('budap.txt').read().split('\f'),302):
    if not 308<=page<=314:continue
    for line in t.splitlines():
        l=line.strip()
        if len(l.split())==1 and l.isalpha() and l[0].isupper():name=l;continue
        if not re.match(r'^19(00|20|30|41|49|4\?) ',l):continue
        y=int(l[:4].replace('?','9'));args=l[4:].replace(' OJ ',' 0,1 ').replace(' U ',' 1,1 ').replace(' ÍJ ',' 1,1 ').replace(' 11J ',' 11,1 ').replace(' 3J ',' 3,7 ')
        # Extract columns between percentages. The final numeric column concerns bilingualism and is not included.
        cells=re.split(r'\s+\d+[,.]\d(?=\s|$)',args)
        if name=='Békásmegyer' and y==1920:cells[2:3]=['74','41']
        if name=='Pesthidegkút' and y==1920:cells[3]='44'
        if name=='Budatétény' and y==1949:cells[1:2]=['0','3']
        values=[]
        try:
            a=cells[0].split()
            others=[int(v.replace(' ','')) for v in cells[1:4]]
            for j in range(1,len(a)):
                n=int(''.join(a[:j]));hu=int(''.join(a[j:]))
                if len(others)==3 and n==hu+sum(others):values.append([n,hu]+others)
        except:pass
        if len(values)!=1:print('check',name,l,cells[:4])
        else:out.append([page,name,y,*values[0]])
 return out
if __name__=='__main__':
 d=parse_kalmar()
 for y in sorted(set(r[2] for r in d)):
    a=[r for r in d if r[2]==y]
    print(y,len(a),[sum(x) for x in zip(*(r[3:] for r in a))])

