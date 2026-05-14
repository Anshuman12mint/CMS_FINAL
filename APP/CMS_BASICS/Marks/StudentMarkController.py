from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.Utils.Api.Pagination import PageResponse, paginateItems
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.AuthorizationService import AuthorizationService
from APP.CMS_BASICS.Marks.StudentMarkDTO import StudentMarkDTO, StudentMarkWriteRequest
from APP.CMS_BASICS.Marks.StudentMarkRepository import StudentMarkRepository
from APP.CMS_BASICS.Marks.StudentMarkService import StudentMarkService
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Subject.SubjectRepository import SubjectRepository

router = APIRouter(prefix="/api/marks", tags=["marks"], dependencies=[Depends(getCurrentUser)])


def getStudentMarkService(session: Session = Depends(getDbSession)) -> StudentMarkService:
    return StudentMarkService(session, StudentMarkRepository(session), StudentRepository(session), SubjectRepository(session))


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[StudentMarkDTO])
def getMarks(
    studentId: int | None = Query(default=None),
    subjectId: int | None = Query(default=None),
    examType: str | None = Query(default=None),
    sortDir: str = Query(default="desc"),
    currentUser=Depends(getCurrentUser),
    studentMarkService: StudentMarkService = Depends(getStudentMarkService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[StudentMarkDTO]:
    return resolveMarkList(studentId, subjectId, examType, sortDir, currentUser, studentMarkService, authorizationService)


@router.get("/page", response_model=PageResponse[StudentMarkDTO])
def getMarksPage(
    studentId: int | None = Query(default=None),
    subjectId: int | None = Query(default=None),
    examType: str | None = Query(default=None),
    sortDir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=25, ge=1, le=100),
    currentUser=Depends(getCurrentUser),
    studentMarkService: StudentMarkService = Depends(getStudentMarkService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> PageResponse[StudentMarkDTO]:
    return paginateItems(resolveMarkList(studentId, subjectId, examType, sortDir, currentUser, studentMarkService, authorizationService), page, pageSize)


@router.get("/{markId}", response_model=StudentMarkDTO)
def getMark(
    markId: int,
    currentUser=Depends(getCurrentUser),
    studentMarkService: StudentMarkService = Depends(getStudentMarkService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StudentMarkDTO:
    mark = studentMarkService.findMark(markId)
    student = studentMarkService.findStudent(mark.studentId)
    subject = studentMarkService.findSubject(mark.subjectId)
    if authorizationService.isStudent(currentUser):
        authorizationService.ensureStudentAccess(currentUser, student)
    elif authorizationService.isTeacher(currentUser):
        if not authorizationService.canAccessStudent(currentUser, student) or not authorizationService.canAccessSubject(currentUser, subject):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")
    elif not authorizationService.isAdminOrStaff(currentUser):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")
    return studentMarkService.toDto(mark)


@router.post("", response_model=StudentMarkDTO, status_code=status.HTTP_201_CREATED)
def createMark(
    request: StudentMarkWriteRequest,
    currentUser=Depends(getCurrentUser),
    studentMarkService: StudentMarkService = Depends(getStudentMarkService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StudentMarkDTO:
    student = studentMarkService.findStudent(request.studentId)
    subject = studentMarkService.findSubject(request.subjectId)
    authorizationService.ensureMarkMutationAccess(currentUser, student, subject)
    return studentMarkService.createMark(request)


@router.put("/{markId}", response_model=StudentMarkDTO)
def updateMark(
    markId: int,
    request: StudentMarkWriteRequest,
    currentUser=Depends(getCurrentUser),
    studentMarkService: StudentMarkService = Depends(getStudentMarkService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StudentMarkDTO:
    student = studentMarkService.findStudent(request.studentId)
    subject = studentMarkService.findSubject(request.subjectId)
    authorizationService.ensureMarkMutationAccess(currentUser, student, subject)
    return studentMarkService.updateMark(markId, request)


@router.delete("/{markId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteMark(
    markId: int,
    currentUser=Depends(getCurrentUser),
    studentMarkService: StudentMarkService = Depends(getStudentMarkService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    mark = studentMarkService.findMark(markId)
    student = studentMarkService.findStudent(mark.studentId)
    subject = studentMarkService.findSubject(mark.subjectId)
    authorizationService.ensureMarkMutationAccess(currentUser, student, subject)
    studentMarkService.deleteMark(markId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def resolveMarkList(
    studentId: int | None,
    subjectId: int | None,
    examType: str | None,
    sortDir: str,
    currentUser,
    studentMarkService: StudentMarkService,
    authorizationService: AuthorizationService,
) -> list[StudentMarkDTO]:
    if authorizationService.isAdminOrStaff(currentUser):
        return studentMarkService.getMarks(studentId, subjectId=subjectId, examType=examType, sortDir=sortDir)
    if authorizationService.isStudent(currentUser):
        currentStudent = authorizationService.requireCurrentStudent(currentUser)
        if studentId is not None and studentId != currentStudent.studentId:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students can only view their own marks")
        return studentMarkService.getMarks(currentStudent.studentId, subjectId=subjectId, examType=examType, sortDir=sortDir)
    if authorizationService.isTeacher(currentUser):
        if studentId is not None:
            student = studentMarkService.findStudent(studentId)
            authorizationService.ensureStudentAccess(currentUser, student)
        if subjectId is not None:
            subject = studentMarkService.findSubject(subjectId)
            authorizationService.ensureSubjectAccess(currentUser, subject)
        items = studentMarkService.getMarks(studentId, subjectId=subjectId, examType=examType, sortDir=sortDir)
        return [
            item
            for item in items
            if item.studentId is not None
            and item.subjectId is not None
            and authorizationService.canAccessStudent(currentUser, studentMarkService.findStudent(item.studentId))
            and authorizationService.canAccessSubject(currentUser, studentMarkService.findSubject(item.subjectId))
        ]
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")
