#include <iostream>


class IntArray2{
    int width;
    int height;
    int *matrix;
public:
    IntArray2();
    IntArray2(int,int);
    IntArray2(const IntArray2&);
    IntArray2(IntArray2&&);
    ~IntArray2();
    class IntArray2_exception{};
    IntArray2& operator=(const IntArray2&);
    IntArray2& operator=(IntArray2&&);
    int& operator()(int,int);
    friend std::ostream& operator<<(std::ostream&,const IntArray2&);
    int Width() const;
    int Height() const;
};
IntArray2::IntArray2(){
    width = 100;
    height = 100;
    matrix = new int[10000]{};
}
IntArray2::IntArray2(int a,int b){
    if(a<=0 || b <= 0)
        throw IntArray2_exception();
    width = b;
    height = a;
    matrix = new int[a*b]{};
}
IntArray2::IntArray2(const IntArray2& a){
    width = a.width;
    height = a.height;
    matrix = new int[width*height];
    for(int i = 0;i<height;i++)
        for(int j = 0;j<width;j++)
            matrix[i*width+j] = a.matrix[i*width+j];
}
IntArray2::IntArray2(IntArray2&& a){
    width = a.width;
    height = a.height;
    matrix = a.matrix;
    a.width = 0;
    a.height = 0;
    a.matrix = nullptr;
}
IntArray2::~IntArray2(){
    delete[] matrix;
}
IntArray2& IntArray2::operator=(const IntArray2& a){
    if(this == &a) return *this;
    int *newM = new int[a.width * a.height];
    this->width = a.width;
    this->height = a.height;
    for(int i = 0;i<height;i++)
        for(int j = 0;j<width;j++)
            newM[i*width+j] = a.matrix[i*width+j];
    delete[] matrix;
    matrix = newM;
    return *this;
}
IntArray2& IntArray2::operator=(IntArray2&& a){
    if(this == &a) return *this;
    delete []this->matrix;
    width = a.width;
    height = a.height;
    matrix = a.matrix;
    a.width = 0;
    a.height = 0;
    a.matrix = nullptr;
    return *this;
}
int& IntArray2::operator()(int h,int w){
    if(w<0 || h<0 || w>= width || h>= height)
        throw IntArray2_exception();
    return matrix[h*width+w];
}
std::ostream& operator<<(std::ostream& out,const IntArray2& a){
    for(int i = 0;i<a.height;i++){
        for(int j = 0;j<a.width;j++){
            if(j>0) out<<" ";
            out<<a.matrix[i*a.width + j];
        }
        out<<std::endl;
     }
    return out;
}
int IntArray2::Height() const{
    return height;
}
int IntArray2::Width() const{
    return width;
}

int main()
{
    try
    {
        int h,w;
        std::cin>>h>>w;
        IntArray2 a{h,w};

        for(int i=0; i<h; i++)
            for(int j=0; j<w; j++)
                std::cin>>a(i,j);

        std::cout << "Array a: \n" << a << std::endl;

        IntArray2 b;
        b = a;
        std::cout << "Array b: \n";
        std::cout << b.Height() << " " << b. Width() << std::endl;
        for(int i=0; i<b.Height(); i++)
        {
            std::cout << b(i,0);
            for(int j=1; j<b.Width(); j++)
            {
                std::cout << " " << b(i,j);
            }
            std::cout << std::endl;
        }
         std::cout << std::endl;

        IntArray2 c{a.Width(),a.Height()};
        for(int i=0; i<a.Height(); i++)
        {
            for(int j=0; j<a.Width(); j++)
                c(j,i) = a(i,j);
        }

        std::cout << "Array c: \n" << c << std::endl;

        std::cin >> c(0,c.Width()+1);
    }
    catch(IntArray2::IntArray2_exception)
    {
        std::cout<<"Error!\n";
    }

    return 0;
}