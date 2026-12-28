#include <iostream>
#include <utility>

class IntSequence{
    int *data;
    int size;
    int capacity;
public:
    IntSequence(){
        data = nullptr;
        size = 0;
        capacity = 0;
    }
    IntSequence(int n){
        if(n < 0) throw IntSequence_exception();
        size = n;
        capacity = n;
        data = n > 0 ? new int[n]{} : nullptr;
    }
    IntSequence(const IntSequence& a){
        size = a.size;
        capacity = a.capacity;
        data = capacity > 0 ? new int[capacity] : nullptr;
        for(int i = 0;i<a.size;i++)
            data[i] = a.data[i];
    }
    IntSequence(IntSequence&& a){
      //  delete[] this->data;
        size = a.size;
        capacity = a.capacity;
        this->data = a.data;
        a.size = 0;
        a.capacity = 0;
        a.data = nullptr;
    }
    ~IntSequence(){
        delete[] data;
    }
    IntSequence& operator=(const IntSequence& a){
        if(this == &a)
            return *this;
        /*this->size = a.size;
        this->capacity = a.capacity;
        delete []this->data;
        this->data = new int[this->capacity]{};
        for(int i = 0;i<a.size;i++)
            this->data[i] = a.data[i];
        return *this;*/
        int *newData = nullptr;

        if(a.capacity > 0){
            newData = new int[a.capacity]{};
            
            for(int i = 0;i < a.size; i++)
                newData[i] = a.data[i];
        }

        delete[] data;

        data = newData;
        size = a.size;
        capacity = a.capacity;
        return *this;
    }
    IntSequence& operator=(IntSequence&& a){
        if(this == &a) 
            return *this;
        delete[] this->data;
        size = a.size;
        capacity = a.capacity;
        this->data = a.data;
        a.size = 0;
        a.capacity = 0;
        a.data = nullptr;
        return *this;
    }
    int& operator[](int index){
        if(index < 0 || index >= size)
            throw IntSequence_exception();
        return this->data[index];
    }
    const int& operator[](int index) const{
        if(index < 0 || index >= size)
            throw IntSequence_exception();
        return this->data[index];
    }
    IntSequence operator+(const IntSequence& a) const{
        IntSequence t(this->size+a.size);
        for(int i = 0;i<this->size;i++)
           t.data[i] = this->data[i];
        for(int j = 0;j<a.size;j++)
           t.data[j+this->size] = a.data[j];
        return t;
    }
    IntSequence& operator+=(const IntSequence& a){
        if(this->capacity <= this->size + a.size){  //扩容
            IntSequence t(this->size + a.size);
            for(int i = 0;i < this->size;i++)
            {
                t.data[i] = this->data[i];       
            }//复制值
            for(int i = 0;i < a.size;i++)
            {
                t.data[i+this->size] = a.data[i];       
            }//复制值
            delete[] this->data;
            this->size = t.size;
            this->capacity = t.capacity;
            this->data = t.data;
            t.size = 0;
            t.capacity = 0;
            t.data = nullptr;
            return *this;
        }
        else{
            for(int i = 0;i < a.size;i++){
                this->data[i + this->size] = a.data[i];
            }
            this->size += a.size;
            return *this;
        }
    }
    friend std::ostream& operator<<(std::ostream& out,const IntSequence& a){
        for(int i = 0;i<a.size;i++){
            out<<a.data[i];
            if(i != a.size-1)
                out<<" ";
        }
        return out;
    }
    void push_back(int value){
        if(this->size < this->capacity){
            this->data[size] = value;
            this->size++;
        }
        else{
            /*if(this->size == 0){
                this->size ++;
                this->capacity ++;
                this->data = new int [1];
                this->data[0] = value;
            }
            else{
                IntSequence a(this->capacity);
                for(int i = 0;i < this->size ; i++ ){
                    a.data[i] = this->data[i];
                }
                a.data[this->size] = value;
                *this = std::move(a);
            }*/
           int newCapacity = capacity == 0 ? 1 : capacity * 2;
           int *newData = new int[newCapacity];

           for(int i = 0;i < size; i++)
                newData[i] = data[i];
            
           newData[size] = value;
           
           delete[] data;

           data = newData;
           capacity = newCapacity;
           size++;
        }
    }
    void insert(int index, int value){
        if(index < 0 || index > this->size)
            throw IntSequence_exception();
        if(this->size + 1 > this->capacity){ //扩容
            /*IntSequence a(2*this->capacity);
            int j = 0 ;
            for(int i = 0;i < this->size ; i++,j++){
                    if(i == index) {
                        a.data[index] = value;
                        j++;
                    }
                    a.data[j] = this->data[i];
                }
            *this = std::move(a);*/
            int newCapacity = capacity == 0 ? 1 : capacity * 2;
            
            int *newData = new int[newCapacity];
            
            for(int i = 0;i < index; i++)
                newData[i] = data[i];

            newData[index] = value;

            for(int i = index;i<size;i++)
                newData[i+1] = data[i];
            
            delete[] data;
            data = newData;
            capacity = newCapacity;
            size ++;
        }
        else{
            for(int i = this->size;i > index;i--)
                this->data[i] = this->data[i-1];
            this->data[index] = value;
            this->size ++;
        }
    }
    void erase(int index){
        if(index < 0 || index >= this->size)
            throw IntSequence_exception();
        for(int i = index;i < this->size-1;i++)
            this->data[i] = this->data[i+1];
        this->data[this->size-1] = 0;
        this->size--;
    }
    int Size() const{
        return this->size;
    }
    int Capacity() const{
        return this->capacity;
    }
    class IntSequence_exception {};
};
// 检查序列内容是否符合预期
int failures = 0;

void checkSequence(const char* name,
                   const IntSequence& a,
                   const int expected[],
                   int n)
{
    bool ok = (a.Size() == n);

    if(ok){
        for(int i = 0; i < n; i++){
            if(a[i] != expected[i]){
                ok = false;
                break;
            }
        }
    }

    if(a.Size() > a.Capacity())
        ok = false;

    std::cout << (ok ? "[PASS] " : "[FAIL] ") << name << std::endl;

    if(!ok){
        failures++;
        std::cout << "       Actual: " << a << std::endl;
        std::cout << "       Size: " << a.Size()
                  << ", Capacity: " << a.Capacity() << std::endl;
    }
}

#include <iostream>
#include <utility>
#include <initializer_list>

// 全局测试失败计数

// 检查序列内容
void checkSequence(
    const char* name,
    const IntSequence& a,
    std::initializer_list<int> expected
){
    bool ok = (a.Size() == static_cast<int>(expected.size()));

    if(ok){
        int i = 0;
        for(int value : expected){
            if(a[i] != value){
                ok = false;
                break;
            }
            i++;
        }
    }

    if(a.Size() > a.Capacity())
        ok = false;

    std::cout << (ok ? "[PASS] " : "[FAIL] ")
              << name << std::endl;

    if(!ok){
        failures++;
        std::cout << "       Actual: " << a << std::endl;
        std::cout << "       Size: " << a.Size()
                  << ", Capacity: " << a.Capacity()
                  << std::endl;
    }
}

int main(){

    std::cout << "========== 1. Construction ==========\n";

    IntSequence a;
    checkSequence("Default construction", a, {});

    IntSequence b(3);
    checkSequence("Parameterized construction",
                  b, {0, 0, 0});

    b[0] = 10;
    b[1] = 20;
    b[2] = 30;

    checkSequence("Subscript modification",
                  b, {10, 20, 30});


    std::cout << "\n========== 2. Copy construction ==========\n";

    IntSequence c(b);

    checkSequence("Copy construction",
                  c, {10, 20, 30});

    c[0] = 100;

    checkSequence("Deep copy: original unchanged",
                  b, {10, 20, 30});

    checkSequence("Deep copy: copied object modified",
                  c, {100, 20, 30});


    std::cout << "\n========== 3. Copy assignment ==========\n";

    IntSequence d(1);
    d = b;

    checkSequence("Copy assignment",
                  d, {10, 20, 30});

    d = d;

    checkSequence("Self copy assignment",
                  d, {10, 20, 30});


    std::cout << "\n========== 4. Move construction ==========\n";

    IntSequence e(3);

    e[0] = 1;
    e[1] = 2;
    e[2] = 3;

    IntSequence f(std::move(e));

    checkSequence("Move construction",
                  f, {1, 2, 3});

    checkSequence("Moved-from object",
                  e, {});


    std::cout << "\n========== 5. Move assignment ==========\n";

    IntSequence g(2);

    g[0] = 99;
    g[1] = 88;

    g = std::move(f);

    checkSequence("Move assignment",
                  g, {1, 2, 3});

    checkSequence("Moved-from object",
                  f, {});

    g = std::move(g);

    checkSequence("Self move assignment",
                  g, {1, 2, 3});


    std::cout << "\n========== 6. operator+ ==========\n";

    IntSequence h(2);

    h[0] = 10;
    h[1] = 20;

    IntSequence i(3);

    i[0] = 30;
    i[1] = 40;
    i[2] = 50;

    IntSequence j = h + i;

    checkSequence("operator+",
                  j, {10, 20, 30, 40, 50});

    checkSequence("operator+ original left unchanged",
                  h, {10, 20});

    checkSequence("operator+ original right unchanged",
                  i, {30, 40, 50});


    std::cout << "\n========== 7. operator+= ==========\n";

    IntSequence k(2);

    k[0] = 1;
    k[1] = 2;

    IntSequence l(1);
    l[0] = 3;

    k += l;

    checkSequence("operator+= with expansion",
                  k, {1, 2, 3});

    k += k;

    checkSequence("Self operator+=",
                  k, {1, 2, 3, 1, 2, 3});


    std::cout << "\n========== 8. push_back ==========\n";

    IntSequence m;

    m.push_back(10);

    checkSequence("push_back: capacity 0",
                  m, {10});

    m.push_back(20);
    m.push_back(30);
    m.push_back(40);
    m.push_back(50);
    m.push_back(60);

    checkSequence("push_back: multiple expansions",
                  m, {10, 20, 30, 40, 50, 60});


    std::cout << "\n========== 9. insert ==========\n";

    IntSequence n(3);

    n[0] = 10;
    n[1] = 20;
    n[2] = 30;

    // 头部插入
    n.insert(0, 5);

    checkSequence("insert at beginning",
                  n, {5, 10, 20, 30});

    // 中间插入
    n.insert(2, 15);

    checkSequence("insert in middle",
                  n, {5, 10, 15, 20, 30});

    // 尾部插入
    n.insert(n.Size(), 40);

    checkSequence("insert at end",
                  n, {5, 10, 15, 20, 30, 40});


    std::cout << "\n========== 10. erase ==========\n";

    n.erase(0);

    checkSequence("erase at beginning",
                  n, {10, 15, 20, 30, 40});

    n.erase(2);

    checkSequence("erase in middle",
                  n, {10, 15, 30, 40});

    n.erase(n.Size() - 1);

    checkSequence("erase at end",
                  n, {10, 15, 30});


    std::cout << "\n========== 11. const object ==========\n";

    const IntSequence& cn = n;

    if(cn[0] == 10)
        std::cout << "[PASS] Const subscript access\n";
    else{
        std::cout << "[FAIL] Const subscript access\n";
        failures++;
    }


    std::cout << "\n========== 12. Exception testing ==========\n";

    bool caught = false;

    try{
        n[n.Size()];
    }
    catch(const IntSequence::IntSequence_exception&){
        caught = true;
    }

    std::cout << (caught ? "[PASS] " : "[FAIL] ")
              << "Out-of-range subscript\n";

    if(!caught) failures++;


    caught = false;

    try{
        n.insert(n.Size() + 1, 99);
    }
    catch(const IntSequence::IntSequence_exception&){
        caught = true;
    }

    std::cout << (caught ? "[PASS] " : "[FAIL] ")
              << "Invalid insert index\n";

    if(!caught) failures++;


    caught = false;

    try{
        n.erase(n.Size());
    }
    catch(const IntSequence::IntSequence_exception&){
        caught = true;
    }

    std::cout << (caught ? "[PASS] " : "[FAIL] ")
              << "Invalid erase index\n";

    if(!caught) failures++;


    caught = false;

    try{
        IntSequence invalid(-1);
    }
    catch(const IntSequence::IntSequence_exception&){
        caught = true;
    }

    std::cout << (caught ? "[PASS] " : "[FAIL] ")
              << "Negative size construction\n";

    if(!caught) failures++;


    std::cout << "\n========== Final result ==========\n";

    if(failures == 0)
        std::cout << "All tests passed!\n";
    else
        std::cout << failures << " test(s) failed!\n";

    return failures == 0 ? 0 : 1;
}
